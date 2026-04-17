from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List


_LONG_TERM_RULES: List[Dict[str, Any]] = []


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_\u4e00-\u9fff]+", text.lower()))


def add_long_term_rule(trigger: str, rule: str, session_id: str) -> None:
    if not rule.strip():
        return
    _LONG_TERM_RULES.append(
        {
            "trigger": trigger,
            "rule": rule,
            "session_id": session_id,
            "created_at": datetime.utcnow().isoformat(),
        }
    )


def get_relevant_rules(text: str, top_k: int = 3) -> List[str]:
    tokens = _tokenize(text)
    if not tokens:
        return []

    scored = []
    for item in _LONG_TERM_RULES:
        trigger_tokens = _tokenize(item["trigger"])
        overlap = len(tokens.intersection(trigger_tokens))
        if overlap > 0:
            scored.append((overlap, item["rule"]))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [rule for _, rule in scored[:top_k]]


def clear_long_memory() -> None:
    _LONG_TERM_RULES.clear()

