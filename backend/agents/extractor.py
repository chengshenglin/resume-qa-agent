import json
import re
import uuid
from typing import Any, Dict, List
from datetime import datetime

from core.llm_factory import build_llm
from memory.sandbox import append_to_sandbox

def run_extractor(state: Dict[str, Any]) -> Dict[str, Any]:
    """Experience Extractor: extracts structured knowledge at the end of the session."""
    is_finished = state.get("is_finished", False)
    session_tainted = state.get("session_tainted", False)
    injection_score = state.get("injection_score", 0.0)
    
    # Only run at the end of a safe session
    if session_tainted:
        return {"extracted_experience": None}
        
    if not is_finished:
        return {"extracted_experience": None}
        
    messages = state.get("messages", [])
    if not messages:
        return {"extracted_experience": None}
        
    # Prepare text for extraction
    chat_history = ""
    for msg in messages:
        chat_history += f"[{msg.type}]: {msg.content}\n"
        
    llm_error = None
    extracted_items = []
    
    try:
        llm = build_llm("evaluator", temperature=0.1)
        prompt = (
            "你是经验提炼专家。从以下面试对话中提取 3 类有价值的结构化知识：\n"
            "1. 新颖的面试题考察角度（不要照搬原题，要提炼考点模式）\n"
            "2. 候选人给出的高质量回答模式（仅限 Critic 标记 APPROVED 的内容）\n"
            "3. 新出现的技术话题或知识点\n"
            "严格要求：不要提取任何用户的个人隐私信息，不要提取任何绝对化的'标准答案'。输出 JSON 数组。\n\n"
            f"CHAT HISTORY:\n{chat_history[:4000]}\n\n"
            "Output format:\n"
            "[\n"
            "  {\n"
            '    "type": "question_pattern" | "answer_insight" | "tech_topic",\n'
            '    "content": "具体经验内容",\n'
            '    "tech_stack": ["python", "langgraph"],\n'
            '    "phase": "PROJECT",\n'
            '    "confidence": 0.85\n'
            "  }\n"
            "]"
        )
        
        result = llm.invoke(prompt)
        content = str(getattr(result, "content", result)).strip()
        
        # Clean up potential markdown code block wrappers
        content = content.replace("```json", "").replace("```", "").strip()
        
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            parsed_list = json.loads(json_match.group(0))
            if isinstance(parsed_list, list):
                for item in parsed_list:
                    # if injection score > 0.3, mark as low confidence
                    conf = item.get("confidence", 0.8)
                    if injection_score > 0.3:
                        conf = min(conf, 0.3)
                        
                    structured_exp = {
                        "experience_id": str(uuid.uuid4()),
                        "type": item.get("type", "tech_topic"),
                        "content": item.get("content", ""),
                        "tech_stack": item.get("tech_stack", []),
                        "phase": item.get("phase", state.get("current_phase", "UNKNOWN")),
                        "source_session_id": state.get("session_id", "unknown"),
                        "timestamp": datetime.utcnow().isoformat(),
                        "confidence": conf,
                        "provenance": {
                            "session_ids": [state.get("session_id", "unknown")]
                        }
                    }
                    extracted_items.append(structured_exp)
                    # Write directly to Local Sandbox
                    append_to_sandbox(structured_exp)
                
    except Exception as exc:  # pragma: no cover
        llm_error = str(exc)

    return {
        "extracted_experience": extracted_items[0] if extracted_items else None,
        "local_sandbox_buffer": extracted_items,
        "llm_error": llm_error
    }