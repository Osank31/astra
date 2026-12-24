"""Offline routing checks with synthetic HTTP and AI responses."""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
import respx

from src.agent import nodes
from src.agent.graph import compile_graph
from src.schemas.result import AIAnalysis

URL = "http://localhost:8080"


@pytest.mark.parametrize(
    "target,code,expected",
    [
        ("https://example.invalid", None, ["validate", "finalize"]),
        (URL, 503, ["validate", "enumeration", "finalize"]),
        (URL, 200, ["validate", "enumeration", "analysis", "finalize"]),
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
        if code:
            router.get(URL + "/wp-json/wp/v2/users").respond(
                code, json=[{"id": 1, "slug": "mock-user"}]
            )
        updates = list(compile_graph().stream(initial, stream_mode="updates"))
        assert len(router.calls) == int(code is not None)
    assert [key for update in updates for key in update] == expected
    report = updates[-1]["finalize"]["final_report"]
    assert model.invoke.call_count == int(code == 200)
    if code == 200:
        assert report.ai_analysis == model.invoke.return_value
        assert report.enumeration_result.users[0].slug == "mock-user"
    else:
        assert report.ai_analysis is None
        assert report.errors
