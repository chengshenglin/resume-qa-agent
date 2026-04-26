import json
import re
from typing import Any, Dict, List

from core.llm_factory import build_llm


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "1", "yes", "y"}:
            return True
        if low in {"false", "0", "no", "n"}:
            return False
    return False


def critic_quality_check(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Critic agent Mode A (Quality Check):
    Used in the inner loop to check whether draft is specific enough.
    """
    draft = str(state.get("draft_answer", ""))
    feedback: List[str] = []
    llm_error = None
    approved = False
    
    try:
        llm = build_llm("critic", temperature=0.1)
        
        prompt = (
            "You are an expert technical interview quality inspector.\n"
            "Review the following draft interview question.\n"
            "Criteria:\n"
            "1. Must be detailed enough (not too brief).\n"
            "2. Must contain clear instructions for the candidate to answer.\n"
            "3. Must include a dimension of performance or complexity trade-offs.\n\n"
            f"DRAFT QUESTION:\n{draft}\n\n"
            "Respond strictly in JSON format:\n"
            "{\n"
            '  "is_approved": true | false,\n'
            '  "feedback": ["reason 1", "reason 2"] // empty if approved\n'
            "}"
        )
        
        result = llm.invoke(prompt)
        content = str(getattr(result, "content", result)).strip()
        content = content.replace("```json", "").replace("```", "").strip()
        
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group(0))
            approved = _coerce_bool(parsed.get("is_approved", False))
            parsed_feedback = parsed.get("feedback", [])
            if isinstance(parsed_feedback, list):
                feedback = [str(item) for item in parsed_feedback if str(item).strip()]
            elif isinstance(parsed_feedback, str) and parsed_feedback.strip():
                feedback = [parsed_feedback.strip()]
            else:
                feedback = []
            
            # fallback rules if LLM didn't catch obvious issues
            if not feedback and not approved:
                feedback.append("未通过质量检测。")
        else:
            feedback.append("解析质检结果失败。")
            
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)
        # Fallback to simple rules
        if len(draft) < 30:
            feedback.append("问题过短，缺少可评估细节。")
        if "请你" not in draft:
            feedback.append("缺少明确的作答指令。")
        if "性能" not in draft:
            feedback.append("缺少性能权衡维度。")
        approved = len(feedback) == 0

    return {
        "is_approved": approved,
        "feedback": feedback,
        "llm_error": llm_error,
    }


def critic_promotion_review(experience: Dict[str, Any], similar_kb_entries: List[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Critic agent Mode B (Promotion Review):
    Used in the outer loop to decide whether a candidate experience from the local sandbox
    should be promoted to the Global RAG KB.
    """
    llm_error = None
    verdict = "REJECT"
    score = 0.0
    reason = "Default reject"
    
    try:
        llm = build_llm("critic", temperature=0.1)
        
        kb_context = "None"
        if similar_kb_entries:
            kb_context = "\n".join([str(e.get("content", e)) for e in similar_kb_entries])
            
        prompt = (
            "You are the Global Knowledge Base Gatekeeper.\n"
            "Review the following candidate experience extracted from a session to decide if it should be added to the global KB.\n"
            "Criteria:\n"
            "1. Is it generally applicable (not overly specific to one user)?\n"
            "2. Is it free of biases and incorrect statements?\n"
            "3. Does it conflict with existing KB entries?\n"
            "4. Is the provenance clear?\n\n"
            f"CANDIDATE EXPERIENCE:\n{json.dumps(experience, ensure_ascii=False, indent=2)}\n\n"
            f"EXISTING SIMILAR KB ENTRIES:\n{kb_context}\n\n"
            "Respond strictly in JSON format:\n"
            "{\n"
            '  "decision": "PROMOTE" | "REJECT" | "NEEDS_CONSENSUS",\n'
            '  "score": 0.0 to 1.0,\n'
            '  "reason": "Brief explanation"\n'
            "}"
        )
        
        result = llm.invoke(prompt)
        content = str(getattr(result, "content", result)).strip()
        content = content.replace("```json", "").replace("```", "").strip()
        
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group(0))
            verdict = parsed.get("decision", "REJECT")
            score = float(parsed.get("score", 0.0))
            reason = parsed.get("reason", "Parsed correctly")
            
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "decision": verdict,
        "score": score,
        "reason": reason,
        "llm_error": llm_error,
    }
