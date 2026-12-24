from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from langgraph.graph import END, START, StateGraph

from src.agent import nodes
from src.agent.state import AgentState
from src.schemas.result import AIAnalysis, EnumerationResult

URL = "http://localhost:8080"


@pytest.fixture
def workflow(monkeypatch):
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("ALLOWED_TARGET_HOSTS", '["localhost"]')
    graph = StateGraph(AgentState)
    graph.add_node("validate", nodes.validate_target_node)
    graph.add_node("enumeration", nodes.enumeration_node)
    graph.add_node("analysis", nodes.analysis_node)
    graph.add_node("finalize", nodes.finalize_node)
    graph.add_edge(START, "validate")
    graph.add_conditional_edges("validate", nodes.route_after_validation)
    graph.add_conditional_edges("enumeration", nodes.route_after_enumeration)
    graph.add_edge("analysis", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


@pytest.mark.parametrize("url", ["https://example.org", "http://localhost:9000"])
def test_rejected_target(workflow, monkeypatch, url):
    tool = Mock()
    monkeypatch.setattr(nodes, "check_rest_api_exposure", tool)
    state = workflow.invoke({"target_url": url, "started_at": datetime.now(UTC)})
    assert not state["target_validated"]
    assert state["final_report"].errors
    nodes.enumeration_node({**state, "target_validated": True})
    tool.assert_not_called()


@pytest.mark.parametrize("outcome", ["success", "timeout", "tool_error", "empty"])
def test_report(workflow, monkeypatch, outcome):
    result = EnumerationResult(target_url=URL, status="inconclusive")
    if outcome == "tool_error":
        result.status = "error"
        result.error = "Request timed out"
    elif outcome != "empty":
        result.evidence = ["Unexpected response format"]
    monkeypatch.setattr(nodes, "check_rest_api_exposure", Mock(return_value=result))
    factory = Mock()
    monkeypatch.setattr(nodes, "create_analysis_llm", factory)
    analysis = AIAnalysis(summary="Unexpected response", security_impact="Unknown")
    factory.return_value.invoke.return_value = analysis
    if outcome == "timeout":
        factory.return_value.invoke.side_effect = TimeoutError("sensitive details")
    state = workflow.invoke(
        {"target_url": URL, "started_at": datetime.now(UTC), "errors": ["prior"]}
    )
    report = state["final_report"]
    assert report.enumeration_result == result
    assert (
        report.duration_seconds
        == (report.completed_at - report.started_at).total_seconds()
    )
    assert report.ai_analysis == (analysis if outcome == "success" else None)
    assert report.errors[0] == "prior"
    assert len(report.errors) == (2 if outcome in {"timeout", "tool_error"} else 1)
    assert "sensitive details" not in str(report.errors)
    if outcome in {"empty", "tool_error"}:
        factory.assert_not_called()
