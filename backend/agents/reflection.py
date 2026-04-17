from typing import Any, Dict

from core.llm_factory import build_llm


def run_reflection(state: Dict[str, Any]) -> Dict[str, Any]:
    """Reflection agent: revise draft with critic feedback."""
    draft = str(state.get("draft_answer", ""))
    feedback = state.get("feedback", [])
    revision_count = int(state.get("revision_count", 0)) + 1

    if feedback:
        suffix = "；".join(feedback)
        revised = f"{draft}（补充要求：{suffix}）"
    else:
        revised = draft

    llm_error = None
    try:
        _ = build_llm("reflection", temperature=0.2)
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "draft_answer": revised,
        "revision_count": revision_count,
        "llm_error": llm_error,
    }

