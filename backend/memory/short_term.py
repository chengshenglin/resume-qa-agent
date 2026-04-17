from __future__ import annotations

from datetime import datetime
from typing import Any, Dict


_SHORT_TERM_STORE: Dict[str, Dict[str, Any]] = {}


def load_short_memory(session_id: str) -> Dict[str, Any]:
    return _SHORT_TERM_STORE.get(session_id, {}).copy()


def save_short_memory(session_id: str, workflow_result: Dict[str, Any]) -> None:
    _SHORT_TERM_STORE[session_id] = {
        "last_question": workflow_result.get("current_question", ""),
        "last_output": workflow_result.get("final_output", ""),
        "last_feedback": workflow_result.get("feedback", []),
        "updated_at": datetime.utcnow().isoformat(),
    }


def clear_short_memory() -> None:
    _SHORT_TERM_STORE.clear()

