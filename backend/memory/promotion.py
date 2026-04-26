from __future__ import annotations

from datetime import datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, Callable, Dict, List

from agents.critic import critic_promotion_review
from memory.global_kb import (
    add_to_global_kb,
    apply_memory_decay,
    search_global_kb,
)
from memory.sandbox import read_sandbox, write_sandbox


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return None


def _is_expired(candidate: Dict[str, Any], now: datetime, ttl_hours: int) -> bool:
    created_at = _parse_time(candidate.get("timestamp") or candidate.get("created_at"))
    if not created_at:
        return False
    return created_at < now - timedelta(hours=ttl_hours)


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.strip().lower(), b.strip().lower()).ratio()


def _cluster_candidates(candidates: List[Dict[str, Any]], threshold: float) -> List[List[Dict[str, Any]]]:
    clusters: List[List[Dict[str, Any]]] = []
    for item in candidates:
        content = str(item.get("content", ""))
        matched = False
        for cluster in clusters:
            anchor = str(cluster[0].get("content", ""))
            if _similarity(content, anchor) >= threshold:
                cluster.append(item)
                matched = True
                break
        if not matched:
            clusters.append([item])
    return clusters


def _build_promotable_experience(cluster: List[Dict[str, Any]]) -> Dict[str, Any]:
    first = cluster[0]
    source_session_ids = sorted(
        {
            str(item.get("source_session_id"))
            for item in cluster
            if item.get("source_session_id")
        }
    )
    return {
        "experience_id": str(first.get("experience_id", "")) or f"cluster-{abs(hash(first.get('content', '')))}",
        "type": first.get("type", "tech_topic"),
        "content": first.get("content", ""),
        "tech_stack": first.get("tech_stack", []),
        "phase": first.get("phase", "PROJECT"),
        "source_session_ids": source_session_ids,
        "provenance_tags": {"source_session_ids": source_session_ids},
        "consensus_count": len(source_session_ids),
        "confidence": float(first.get("confidence", 0.8)),
        "last_hit_at": datetime.utcnow().isoformat(),
        "memory_weight": 1.0,
    }


def run_daily_promotion(
    consensus_min_sessions: int = 3,
    similarity_threshold: float = 0.85,
    sandbox_ttl_hours: int = 24,
    critic_review_fn: Callable[[Dict[str, Any], List[Dict[str, Any]]], Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """
    Outer loop promotion job:
    1) Read local sandbox
    2) Drop expired candidates
    3) Semantic-like clustering
    4) Consensus gate
    5) Critic promotion review
    6) Promote to global KB if passed
    7) Apply memory decay
    """
    now = datetime.utcnow()
    review = critic_review_fn or critic_promotion_review
    candidates = read_sandbox()
    if not candidates:
        return {
            "total_candidates": 0,
            "active_candidates": 0,
            "clusters": 0,
            "promoted_count": 0,
            "pending_human_count": 0,
            "rejected_count": 0,
            "kept_for_next_round_count": 0,
            "decayed_count": 0,
            "skipped_reason": "no_candidates",
        }

    active = [c for c in candidates if not _is_expired(c, now, sandbox_ttl_hours)]
    if not active:
        write_sandbox([])
        return {
            "total_candidates": len(candidates),
            "active_candidates": 0,
            "clusters": 0,
            "promoted_count": 0,
            "pending_human_count": 0,
            "rejected_count": 0,
            "kept_for_next_round_count": 0,
            "decayed_count": 0,
            "skipped_reason": "all_expired",
        }

    clusters = _cluster_candidates(active, threshold=similarity_threshold)
    promoted: List[Dict[str, Any]] = []
    pending_human: List[Dict[str, Any]] = []
    rejected_count = 0
    kept_for_next_round: List[Dict[str, Any]] = []

    for cluster in clusters:
        sessions = {
            str(item.get("source_session_id"))
            for item in cluster
            if item.get("source_session_id")
        }
        if len(sessions) < consensus_min_sessions:
            kept_for_next_round.extend(cluster)
            continue

        candidate = _build_promotable_experience(cluster)
        similar_entries = search_global_kb(str(candidate.get("content", "")), k=5)
        verdict = review(candidate, similar_entries)
        score = float(verdict.get("score", 0.0))
        decision = str(verdict.get("decision", "REJECT")).upper()

        if score >= 0.9 and decision == "PROMOTE":
            promoted.append(candidate)
        elif score >= 0.7:
            pending_human.append(candidate)
        else:
            rejected_count += 1

    if promoted:
        add_to_global_kb(promoted)

    write_sandbox(kept_for_next_round + pending_human)
    decayed = apply_memory_decay()

    return {
        "total_candidates": len(candidates),
        "active_candidates": len(active),
        "clusters": len(clusters),
        "promoted_count": len(promoted),
        "pending_human_count": len(pending_human),
        "rejected_count": rejected_count,
        "kept_for_next_round_count": len(kept_for_next_round),
        "decayed_count": decayed,
    }
