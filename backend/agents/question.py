from typing import Any, Dict

from core.llm_factory import build_llm


def run_question(state: Dict[str, Any]) -> Dict[str, Any]:
    """Question agent: generate a targeted draft question or feedback."""
    phase = state.get("current_phase", "PROJECT")
    progress = state.get("phase_progress", {})
    
    # Init progress if empty
    if not progress:
        progress = {
            "PROJECT": {"asked": 0, "quota": 2},
            "ADVANTAGE": {"asked": 0, "quota": 2},
            "CODING": {"asked": 0, "quota": 1}
        }
        
    phases_order = ["PROJECT", "ADVANTAGE", "CODING"]
    is_finished = state.get("is_finished", False)
    
    messages = state.get("messages", [])
    user_answered = len(messages) > 0 and messages[-1].type == "human"

    # If user answered, we should increment the asked count for the current phase
    if user_answered:
        if phase in progress:
            progress[phase]["asked"] += 1

    # Check for phase transition
    if phase in progress and progress[phase]["asked"] >= progress[phase]["quota"]:
        current_idx = phases_order.index(phase)
        if current_idx + 1 < len(phases_order):
            phase = phases_order[current_idx + 1]
        else:
            is_finished = True

    if is_finished:
        draft = "面试已结束。系统正在生成您的最终评估报告，请稍候..."
        return {
            "current_phase": phase,
            "phase_progress": progress,
            "is_finished": True,
            "current_question": draft,
            "draft_answer": draft,
        }

    skills = state.get("resume_data", {}).get("skills", [])
    skill_hint = ", ".join(skills[:3]) if isinstance(skills, list) and skills else "candidate skills"
    short_memory = state.get("short_memory", {})
    memory_hints = state.get("memory_hints", [])
    
    # Generate draft question
    if phase == "PROJECT":
        draft = f"[项目经验] 请你详细说明一个基于 {skill_hint} 的真实项目决策，并解释你如何权衡性能、复杂度和可维护性。"
    elif phase == "ADVANTAGE":
        draft = f"[个人优势] 你的简历中提到了 {skill_hint}。相比于其他候选人，你在这些技术上的核心优势是什么？请举例说明。"
    else:
        draft = f"[代码能力] 假设你需要用 {skill_hint} 实现一个高并发的缓存组件，你会如何设计？请描述核心数据结构和防雪崩策略。"

    if isinstance(short_memory, dict) and short_memory.get("last_question"):
        draft = f"（延续上一轮考点：{short_memory['last_question']}）\n" + draft
    if isinstance(memory_hints, list) and memory_hints:
        draft = draft + f"\n（经验规则：{memory_hints[0]}）"

    llm_error = None
    try:
        _ = build_llm("question", temperature=0.4)
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "current_phase": phase,
        "phase_progress": progress,
        "is_finished": is_finished,
        "current_question": draft,
        "draft_answer": draft,
        "llm_error": llm_error,
    }
