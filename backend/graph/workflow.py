from typing import Any, Dict, Iterator

from langgraph.graph import END, START, StateGraph

from agents.critic import critic_quality_check
from agents.evaluator import run_evaluator
from agents.gatekeeper import run_gatekeeper
from agents.question import run_question
from agents.reflection import run_reflection
from agents.extractor import run_extractor
from memory.long_term import add_long_term_rule, get_relevant_rules
from memory.short_term import load_short_memory, save_short_memory


def gatekeeper_router(state: Dict[str, Any]) -> str:
    if state.get("session_tainted", False) or not state.get("is_safe", True):
        return "end"
    return "question"

def question_router(state: Dict[str, Any]) -> str:
    if state.get("is_finished", False):
        return "evaluator"
    return "critic"

def critic_router(state: Dict[str, Any]) -> str:
    if state.get("is_approved", False):
        return "evaluator"
    if int(state.get("revision_count", 0)) >= 3:
        return "evaluator"
    return "reflection"


def evaluator_router(state: Dict[str, Any]) -> str:
    return "extractor" if state.get("is_finished", False) else "end"


def build_workflow():
    graph = StateGraph(dict)

    graph.add_node("gatekeeper", run_gatekeeper)
    graph.add_node("question", run_question)
    graph.add_node("critic", critic_quality_check)
    graph.add_node("reflection", run_reflection)
    graph.add_node("evaluator", run_evaluator)
    graph.add_node("extractor", run_extractor)

    graph.add_edge(START, "gatekeeper")
    graph.add_conditional_edges(
        "gatekeeper",
        gatekeeper_router,
        {
            "question": "question",
            "end": END,
        },
    )
    graph.add_conditional_edges(
        "question",
        question_router,
        {
            "critic": "critic",
            "evaluator": "evaluator",
        },
    )
    graph.add_conditional_edges(
        "critic",
        critic_router,
        {
            "reflection": "reflection",
            "evaluator": "evaluator",
        },
    )
    graph.add_edge("reflection", "critic")
    graph.add_conditional_edges(
        "evaluator",
        evaluator_router,
        {
            "extractor": "extractor",
            "end": END,
        },
    )
    graph.add_edge("extractor", END)

    return graph.compile()


workflow_app = build_workflow()


def _run_and_collect_full_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Run workflow by streaming updates and folding them onto initial state."""
    full_state = dict(state)
    for event in workflow_app.stream(state, stream_mode="updates"):
        if not isinstance(event, dict) or not event:
            continue
        node_name = next(iter(event.keys()))
        payload = event.get(node_name)
        if isinstance(payload, dict):
            full_state.update(payload)
    return full_state


def _prepare_state(initial_state: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, Any]]:
    session_id = initial_state.get("session_id", "demo-session")
    resume_data = initial_state.get("resume_data", {})
    messages = initial_state.get("messages", [])
    raw_text = str(resume_data.get("raw_text", ""))
    latest_user = str(messages[-1]) if messages else ""
    memory_query = f"{raw_text}\n{latest_user}"
    short_memory = load_short_memory(session_id)
    memory_hints = get_relevant_rules(memory_query)

    state = {
        "session_id": session_id,
        "resume_data": resume_data,
        "current_phase": initial_state.get("current_phase", "PROJECT"),
        "phase_progress": initial_state.get("phase_progress", {}),
        "session_start_time": float(initial_state.get("session_start_time", 0.0)),
        "is_finished": bool(initial_state.get("is_finished", False)),
        "messages": messages,
        "current_question": initial_state.get("current_question", ""),
        "draft_answer": initial_state.get("draft_answer", ""),
        "feedback": initial_state.get("feedback", []),
        "revision_count": int(initial_state.get("revision_count", 0)),
        "is_safe": bool(initial_state.get("is_safe", True)),
        "is_approved": bool(initial_state.get("is_approved", False)),
        
        # Level 2: Memory
        "retrieved_experiences": initial_state.get("retrieved_experiences", []),
        "local_sandbox_buffer": initial_state.get("local_sandbox_buffer", []),
        "extracted_experience": initial_state.get("extracted_experience", None),
        
        # Level 3: Security
        "injection_score": float(initial_state.get("injection_score", 0.0)),
        "poisoning_flags": initial_state.get("poisoning_flags", []),
        "session_tainted": bool(initial_state.get("session_tainted", False)),
        "provenance_tags": initial_state.get("provenance_tags", {}),
        
        # Legacy
        "short_memory": short_memory,
        "memory_hints": memory_hints,
    }
    meta = {
        "session_id": session_id,
        "memory_query": memory_query,
        "short_memory_loaded": bool(short_memory),
        "long_memory_hints": memory_hints,
    }
    return state, meta


def _persist_memory(meta: Dict[str, Any], result: Dict[str, Any]) -> None:
    session_id = str(meta["session_id"])
    memory_query = str(meta["memory_query"])

    # Persist short-term memory on every run.
    save_short_memory(session_id, result)

    # Persist long-term experience rules (simple MVP heuristic).
    if not result.get("is_safe", True):
        add_long_term_rule(
            trigger="prompt injection",
            rule="检测到注入意图时优先拦截并提示用户重写输入。",
            session_id=session_id,
        )
    elif result.get("feedback"):
        add_long_term_rule(
            trigger=memory_query,
            rule=str(result.get("feedback")[0]),
            session_id=session_id,
        )

    result["memory"] = {
        "short_memory_loaded": bool(meta["short_memory_loaded"]),
        "long_memory_hints": meta["long_memory_hints"],
    }


def run_workflow(initial_state: Dict[str, Any]) -> Dict[str, Any]:
    state, meta = _prepare_state(initial_state)
    result = _run_and_collect_full_state(state)
    _persist_memory(meta, result)
    return result


def run_workflow_stream(initial_state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    state, meta = _prepare_state(initial_state)
    last_state: Dict[str, Any] | None = None

    try:
        for event in workflow_app.stream(state, stream_mode="updates"):
            # Expected event shape: {"node_name": {...state updates...}}
            if isinstance(event, dict) and event:
                node_name = next(iter(event.keys()))
                payload = event[node_name]
                if isinstance(payload, dict):
                    last_state = {**(last_state or state), **payload}
                yield {
                    "type": "node",
                    "node": node_name,
                    "payload": payload,
                }
    except Exception as exc:
        yield {"type": "error", "message": f"stream_failed:{exc}"}

    final_state = last_state if last_state is not None else _run_and_collect_full_state(state)
    _persist_memory(meta, final_state)
    yield {"type": "final", "result": final_state}
