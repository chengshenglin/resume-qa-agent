from typing import Any, Dict, List

from core.llm_factory import build_llm


def run_critic(state: Dict[str, Any]) -> Dict[str, Any]:
    """Critic agent: check whether draft is specific enough."""
    draft = str(state.get("draft_answer", ""))
    feedback: List[str] = []

    if len(draft) < 30:
        feedback.append("问题过短，缺少可评估细节。")
    if "请你" not in draft:
        feedback.append("缺少明确的作答指令。")
    if "性能" not in draft:
        feedback.append("缺少性能权衡维度。")

    approved = len(feedback) == 0

    llm_error = None
    try:
        _ = build_llm("critic", temperature=0.1)
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "is_approved": approved,
        "feedback": feedback,
        "llm_error": llm_error,
    }

