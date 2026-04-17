from core.llm_factory import resolve_model_for_agent


def test_agent_model_routing_policy():
    assert resolve_model_for_agent("gatekeeper") == "deepseek-chat"
    assert resolve_model_for_agent("question") == "deepseek-chat"
    assert resolve_model_for_agent("critic") == "deepseek-reasoner"
    assert resolve_model_for_agent("reflection") == "deepseek-reasoner"
    assert resolve_model_for_agent("evaluator") == "deepseek-chat"


def test_unknown_agent_falls_back_to_chat():
    assert resolve_model_for_agent("unknown") == "deepseek-chat"

