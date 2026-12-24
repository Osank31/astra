"""Offline routing checks with synthetic HTTP and AI responses."""

import json
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
import respx

from src.agent import nodes
from src.agent.graph import compile_graph, run_agent
from src.reporting.console import display_report
from src.reporting.json_report import save_report
from src.schemas.result import AIAnalysis

URL = "http://localhost:8080"


@pytest.mark.parametrize(
    "code,body",
    [
        (
            200,
            {
                "code": "rest_forbidden",
                "message": "Authentication is required.",
                "data": {"status": 401},
            },
        ),
        (200, [{"id": 1, "slug": "mock", "extra": {"raw": "[bold]mock[/bold]"}}]),
        (403, {"code": "mock_denial"}),
        (503, {"error": "mock unavailable"}),
        (200, []),
        (200, None),
    ],
)
def test_response_reaches_model_and_reports(monkeypatch, tmp_path, capsys, code, body):
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("ALLOWED_TARGETS", '["localhost"]')
    model = Mock()
    model.invoke.return_value = AIAnalysis(summary="Mock", security_impact="Mock")
    monkeypatch.setattr(nodes, "create_analysis_llm", lambda: model)
    with respx.mock(assert_all_mocked=True) as router:
        router.get(URL + "/wp-json/wp/v2/users").respond(
            code,
            text=json.dumps(body),
            headers={"Content-Type": "text/html; charset=UTF-8"},
        )
        report = run_agent(URL)
    model.invoke.assert_called_once()
    prompt = json.loads(model.invoke.call_args.args[0][1].content)
    saved = json.loads(save_report(report, tmp_path).read_text(encoding="utf-8"))
    assert report.simple_passwords == {"sample_info": "Sample data based on enumeration result"}
    assert saved["simple_passwords"] == report.simple_passwords
    for data in (prompt, saved["enumeration_result"]):
        assert data["status_code"] == code
        assert data["has_response_json"] is True
        assert data["response_json"] == body
    display_report(report)
    output = capsys.readouterr().out.split("Response JSON\n", 1)[1]
    assert json.JSONDecoder().raw_decode(output)[0] == body
    sample = output.split("Sample result\n", 1)[1]
    assert json.JSONDecoder().raw_decode(sample)[0] == report.sample_result


@pytest.mark.parametrize(
    "target,code,expected",
    [
        ("https://example.invalid", None, ["validate", "finalize"]),
        (URL, 503, ["validate", "enumeration", "finalize"]),
        (URL, 200, ["validate", "enumeration", "analysis", "sample", "finalize"]),
    ],
)
def test_mock_execution_order(monkeypatch, target, code, expected):
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("ALLOWED_TARGETS", '["localhost"]')
    model = Mock()
    model.invoke.return_value = AIAnalysis(
        summary="Mock summary", security_impact="Mock impact"
    )
    monkeypatch.setattr(nodes, "create_analysis_llm", lambda: model)
    initial = {"target_url": target, "started_at": datetime.now(UTC), "errors": []}
    with respx.mock(assert_all_mocked=True) as router:
        if code == 503:
            router.get(URL + "/wp-json/wp/v2/users").respond(code, text="Unavailable")
        elif code:
            router.get(URL + "/wp-json/wp/v2/users").respond(
                code, json=[{"id": 1, "slug": "mock-user"}]
            )
        updates = list(compile_graph().stream(initial, stream_mode="updates"))
        assert len(router.calls) == int(code is not None)
    order = [key for update in updates for key in update]
    if code == 200:
        order[2:4] = sorted(order[2:4])  # Parallel nodes may finish in either order.
    assert order == expected
    report = updates[-1]["finalize"]["final_report"]
    assert model.invoke.call_count == int(code == 200)
    if code == 200:
        assert report.ai_analysis == model.invoke.return_value
        assert report.enumeration_result.users[0].slug == "mock-user"
    else:
        assert report.ai_analysis is None
        assert report.sample_result is None
        assert report.errors
