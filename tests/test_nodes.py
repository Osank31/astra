from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from src.agent import nodes
from src.agent.graph import compile_graph, run_agent
from src.schemas.result import AIAnalysis, EnumerationResult

URL = "http://localhost:8080"


def test_unvalidated_node_refuses_tool(monkeypatch):
    tool = Mock()
    monkeypatch.setattr(nodes, "check_rest_api_exposure", tool)
    update = nodes.enumeration_node({"target_url": URL, "target_validated": False})
    assert update["enumeration_result"] is None
    assert update["errors"]
    tool.assert_not_called()


def test_invalid_mock_analysis_preserves_findings(monkeypatch):
    result = EnumerationResult(target_url=URL, status="inconclusive", evidence=["Mock"])
    original = result.model_copy(deep=True)
    model = Mock()
    model.invoke.return_value = {"summary": "Mock missing impact"}
    monkeypatch.setattr(nodes, "create_analysis_llm", lambda: model)
    update = nodes.analysis_node({"enumeration_result": result, "errors": ["prior"]})
    assert update["ai_analysis"] is None
    assert len(update["errors"]) == 1
    assert "prior" not in update["errors"]
    assert result == original
    assert "enumeration_result" not in update


@pytest.fixture
def workflow(monkeypatch):
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("ALLOWED_TARGET_HOSTS", '["localhost"]')
    return compile_graph()


def test_run_agent_isolates_runs(monkeypatch):
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("ALLOWED_TARGET_HOSTS", '["localhost"]')
    result = EnumerationResult(target_url=URL, status="not_exposed", status_code=403)
    tool = Mock(return_value=result)
    model = Mock()
    analysis = AIAnalysis(summary="Access denied", security_impact="Unknown")
    model.invoke.return_value = analysis
    monkeypatch.setattr(nodes, "check_rest_api_exposure", tool)
    monkeypatch.setattr(nodes, "create_analysis_llm", lambda: model)

    rejected = run_agent("https://example.org")
    assert rejected.errors
    assert rejected.enumeration_result is None
    assert rejected.ai_analysis is None
    report = run_agent(URL)
    assert report.errors == []
    assert report.started_at.tzinfo == UTC
    assert report.enumeration_result == result
    assert report.ai_analysis == analysis
    tool.assert_called_once()
    model.invoke.assert_called_once()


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
