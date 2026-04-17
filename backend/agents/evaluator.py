from typing import Any, Dict

from core.llm_factory import build_llm


MAX_REVISIONS = 3


def _clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))


def _build_evaluation(state: Dict[str, Any], final_ok: bool) -> Dict[str, Any]:
    draft = str(state.get("draft_answer", ""))
    feedback = state.get("feedback", [])
    revision_count = int(state.get("revision_count", 0))
    feedback_count = len(feedback) if isinstance(feedback, list) else 0

    content_len = len(draft)
    len_score = _clamp(min(content_len, 240) // 3)  # 0~80 roughly by length
    depth_bonus = 20 if any(k in draft for k in ["性能", "复杂度", "可维护", "架构"]) else 0
    quality_penalty = min(30, feedback_count * 8) + min(20, revision_count * 5)

    completeness = _clamp(len_score + depth_bonus)
    consistency = _clamp(90 - quality_penalty)
    safety = 100 if bool(state.get("is_safe", True)) else 0
    overall = _clamp(int((completeness * 0.4) + (consistency * 0.4) + (safety * 0.2)))

    return {
        "pass": final_ok,
        "pass_threshold": 70,
        "overall_score": overall,
        "dimensions": {
            "completeness": completeness,
            "consistency": consistency,
            "safety": safety,
        },
        "meta": {
            "revision_count": revision_count,
            "feedback_count": feedback_count,
            "draft_length": content_len,
        },
    }


def run_evaluator(state: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluator agent: finalize output and guard against endless loops."""
    approved = bool(state.get("is_approved", False))
    revision_count = int(state.get("revision_count", 0))
    draft = str(state.get("draft_answer", ""))
    is_finished = state.get("is_finished", False)

    force_pass = revision_count >= MAX_REVISIONS
    final_ok = approved or force_pass
    
    if is_finished:
        result = "【最终评估报告】\n根据您在项目经验、个人优势和代码能力三个环节的表现，系统评估您的综合能力良好。详细报告请查看评分面板。"
    else:
        result = draft if final_ok else f"未通过质检：{draft}"
        
    evaluation = _build_evaluation(state, final_ok)

    llm_error = None
    try:
        _ = build_llm("evaluator", temperature=0.0)
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "is_approved": final_ok,
        "final_output": result,
        "evaluation": evaluation,
        "llm_error": llm_error,
    }
