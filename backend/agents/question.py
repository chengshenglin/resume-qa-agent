from typing import Any, Dict

from core.llm_factory import build_llm
from memory.global_kb import search_global_kb


def run_question(state: Dict[str, Any]) -> Dict[str, Any]:
    """Question agent: generate a targeted draft question using RAG."""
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
    
    # RAG Retrieval from Global KB
    search_query = f"phase: {phase}, skills: {skill_hint}"
    retrieved_experiences = []
    try:
        retrieved_experiences = search_global_kb(search_query, k=2)
    except Exception as e:
        print(f"Failed to query Global KB: {e}")
        
    rag_context = ""
    if retrieved_experiences:
        rag_context = "\n".join([f"- {exp.get('content', '')}" for exp in retrieved_experiences])
        
    # Generate draft question using LLM
    llm_error = None
    try:
        llm = build_llm("question", temperature=0.4)
        
        system_prompt = (
            "You are an expert technical interviewer. Generate a challenging and specific interview question.\n"
            "Follow these rules:\n"
            "1. Output ONLY the question text.\n"
            "2. Ensure it's relevant to the candidate's skills and the current phase.\n"
            "3. Make it detailed enough to evaluate their experience."
        )
        
        prompt = f"Phase: {phase}\nCandidate Skills: {skill_hint}\n"
        if rag_context:
            prompt += f"Historical relevant questions from KB:\n{rag_context}\nDo not just copy them, use them as inspiration for new angles.\n"
        
        history = "\n".join([m.content for m in messages[-3:]]) if messages else ""
        if history:
            prompt += f"Recent conversation:\n{history}\n"
            
        prompt += "\nDraft the next interview question. Reply with ONLY the question text."
        
        result = llm.invoke([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ])
        
        draft = str(getattr(result, "content", result)).strip()
        
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)
        # Fallback to hardcoded drafts
        if phase == "PROJECT":
            draft = f"[项目经验] 请你详细说明一个基于 {skill_hint} 的真实项目决策，并解释你如何权衡性能、复杂度和可维护性。"
        elif phase == "ADVANTAGE":
            draft = f"[个人优势] 你的简历中提到了 {skill_hint}。相比于其他候选人，你在这些技术上的核心优势是什么？请举例说明。"
        else:
            draft = f"[代码能力] 假设你需要用 {skill_hint} 实现一个高并发的缓存组件，你会如何设计？请描述核心数据结构和防雪崩策略。"

        if rag_context:
            draft += f"\n\n（参考历史经验角度：\n{rag_context}）"

        if isinstance(short_memory, dict) and short_memory.get("last_question"):
            draft = f"（延续上一轮考点：{short_memory['last_question']}）\n" + draft
        if isinstance(memory_hints, list) and memory_hints:
            draft = draft + f"\n（经验规则：{memory_hints[0]}）"

    return {
        "current_phase": phase,
        "phase_progress": progress,
        "is_finished": is_finished,
        "current_question": draft,
        "draft_answer": draft,
        "retrieved_experiences": retrieved_experiences,
        "llm_error": llm_error,
    }
