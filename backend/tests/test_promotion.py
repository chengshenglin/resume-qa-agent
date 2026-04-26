from datetime import datetime, timedelta

from memory.global_kb import (
    add_to_global_kb,
    clear_global_kb,
    get_all_global_kb_entries,
    rollback_by_session_id,
    apply_memory_decay,
)
from memory.promotion import run_daily_promotion
from memory.sandbox import append_to_sandbox, clear_sandbox


def _append_candidate(content: str, session_id: str):
    append_to_sandbox(
        {
            "experience_id": f"{session_id}-{abs(hash(content))}",
            "type": "tech_topic",
            "content": content,
            "tech_stack": ["python", "langgraph"],
            "phase": "PROJECT",
            "source_session_id": session_id,
            "timestamp": datetime.utcnow().isoformat(),
            "confidence": 0.9,
            "provenance": {"session_ids": [session_id]},
        }
    )


def test_daily_promotion_promotes_consensus_cluster():
    clear_sandbox()
    clear_global_kb()
    base_content = "事件驱动架构下，如何平衡吞吐和一致性"
    _append_candidate(base_content, "s1")
    _append_candidate(base_content, "s2")
    _append_candidate(base_content, "s3")

    def fake_review(_candidate, _similar):
        return {"decision": "PROMOTE", "score": 0.95, "reason": "good"}

    report = run_daily_promotion(critic_review_fn=fake_review)
    assert report["promoted_count"] == 1
    entries = get_all_global_kb_entries()
    assert len(entries) >= 1


def test_rollback_by_session_id_deletes_related_kb_entries():
    clear_global_kb()
    add_to_global_kb(
        [
            {
                "experience_id": "exp-rollback",
                "content": "缓存雪崩防护的面试考察点",
                "source_session_ids": ["sess-a", "sess-b", "sess-c"],
            }
        ]
    )
    deleted = rollback_by_session_id("sess-b")
    assert deleted == 1
    assert len(get_all_global_kb_entries()) == 0


def test_apply_memory_decay_reduces_weight_for_stale_entries():
    clear_global_kb()
    old_hit = (datetime.utcnow() - timedelta(days=40)).isoformat()
    add_to_global_kb(
        [
            {
                "experience_id": "exp-decay",
                "content": "高并发下的限流策略设计",
                "memory_weight": 1.0,
                "last_hit_at": old_hit,
            }
        ]
    )
    updated = apply_memory_decay(idle_days=30, decay_factor=0.9)
    assert updated == 1
    entries = get_all_global_kb_entries()
    assert entries
    assert entries[0]["metadata"]["memory_weight"] == 0.9


def test_daily_promotion_skips_when_no_candidates():
    clear_sandbox()
    report = run_daily_promotion()
    assert report["promoted_count"] == 0
    assert report["skipped_reason"] == "no_candidates"


def test_needs_consensus_decision_wont_promote_even_with_high_score():
    clear_sandbox()
    clear_global_kb()
    content = "如何设计高可用缓存并处理雪崩问题"
    _append_candidate(content, "s1")
    _append_candidate(content, "s2")
    _append_candidate(content, "s3")

    def fake_review(_candidate, _similar):
        return {"decision": "NEEDS_CONSENSUS", "score": 0.95, "reason": "needs manual review"}

    report = run_daily_promotion(critic_review_fn=fake_review)
    assert report["promoted_count"] == 0
    assert report["pending_human_count"] == 1
