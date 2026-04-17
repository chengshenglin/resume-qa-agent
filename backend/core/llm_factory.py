from typing import TYPE_CHECKING, Any

from core.config import settings

if TYPE_CHECKING:
    from langchain_openai import ChatOpenAI


AGENT_MODEL_POLICY = {
    "gatekeeper": "chat",
    "question": "chat",
    "critic": "reasoner",
    "reflection": "reasoner",
    "evaluator": "chat",
}


def resolve_model_for_agent(agent_name: str) -> str:
    role = AGENT_MODEL_POLICY.get(agent_name, "chat")
    if role == "reasoner" and settings.enable_reasoner:
        return settings.openai_reasoner_model
    return settings.openai_model


def build_llm(agent_name: str, temperature: float = 0.2) -> Any:
    from langchain_openai import ChatOpenAI

    model_name = resolve_model_for_agent(agent_name)
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
    )
