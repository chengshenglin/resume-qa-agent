from typing import Any, Dict

from core.llm_factory import build_llm


def run_reflection(state: Dict[str, Any]) -> Dict[str, Any]:
    """Reflection agent: revise draft with critic feedback."""
    draft = str(state.get("draft_answer", ""))
    feedback = state.get("feedback", [])
    revision_count = int(state.get("revision_count", 0)) + 1

    llm_error = None
    try:
        llm = build_llm("reflection", temperature=0.2)
        feedback_text = "；".join([str(f) for f in feedback if str(f).strip()]) or "无"
        prompt = (
            "你是面试问题改写专家。请根据质检反馈重写题目，输出仅包含改写后的题目文本。\n"
            "硬性要求：\n"
            "1. 包含明确作答指令（如“请你...”）。\n"
            "2. 包含性能/复杂度/可维护性至少一个权衡维度。\n"
            "3. 保持与原题技术方向一致，不要偏题。\n\n"
            f"原题：{draft}\n"
            f"反馈：{feedback_text}\n\n"
            "请直接输出改写题目："
        )
        result = llm.invoke(prompt)
        revised = str(getattr(result, "content", result)).strip()
        if not revised:
            revised = draft
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)
        revised = draft

    # Safety fallback: ensure key quality cues exist even when LLM rewrite is weak.
    if "请你" not in revised:
        revised = f"请你基于以下问题进行回答：{revised}"
    if not any(k in revised for k in ["性能", "复杂度", "可维护", "权衡"]):
        revised += "；并说明你的性能、复杂度与可维护性权衡。"

    return {
        "draft_answer": revised,
        "revision_count": revision_count,
        "llm_error": llm_error,
    }
