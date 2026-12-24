import logging
from unittest.mock import Mock

import httpx

from src.agent import nodes
from src.agent.graph import run_agent
from src.reporting.console import display_report
from src.reporting.json_report import save_report
from src.services.http_client import HTTPClient


def test_step_logs_preserve_privacy(caplog, monkeypatch, tmp_path):
    url = "http://localhost:8080"
    monkeypatch.setenv("TARGET_URL", url)
    monkeypatch.setenv("ALLOWED_TARGET_HOSTS", '["localhost"]')
    monkeypatch.setenv("LLM_API_KEY", "private-key")
    response = httpx.Response(200, json=[{"id": 1, "slug": "private-user"}])
    transport = httpx.MockTransport(lambda request: response)
    monkeypatch.setattr(
        nodes,
        "HTTPClient",
        lambda target, timeout: HTTPClient(target, timeout, transport=transport),
    )
    model = Mock()
    model.invoke.side_effect = TimeoutError("private-exception")
    monkeypatch.setattr(nodes, "create_analysis_llm", lambda: model)
    caplog.set_level(logging.INFO, logger="src")
    report = run_agent(url)
    display_report(report)
    save_report(report, tmp_path)

    messages = iter(caplog.messages)
    for step in (
        "Compiled workflow",
        "Target validated",
        "Validation route: enumeration",
        "GET completed",
        "Parsed user record",
        "Enumeration route: analysis, sample",
        "Built analysis prompt",
        "AI analysis failed",
        "Finalized report",
        "Workflow finished",
        "Finished console report",
        "Saved JSON report",
    ):
        assert any(step in message for message in messages), step
    assert caplog.messages.count("Enumeration route: analysis, sample") == 1
    assert caplog.messages.count("Sampled data successfully") == 1
    assert "private-" not in caplog.text
