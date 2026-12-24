from datetime import UTC, datetime
from io import StringIO

import pytest
from rich.console import Console

from src.reporting import console
from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport
from src.schemas.user import DiscoveredUser

URL = "http://localhost:8080"


@pytest.fixture
def render(monkeypatch):
    output = StringIO()
    monkeypatch.setattr(
        console, "console", Console(file=output, width=90, color_system=None)
    )
    now = datetime.now(UTC)

    def render_report(**fields):
        report = FinalReport(
            target_url=URL,
            started_at=now,
            completed_at=now,
            duration_seconds=0,
            **fields,
        )
        original = report.model_copy(deep=True)
        console.display_report(report)
        assert report == original
        return output.getvalue()

    return render_report


def test_complete_report(render):
    user = DiscoveredUser(
        user_id=5, slug="sample", display_name="[bold]Sam[/bold]", evidence_url=URL
    )
    result = EnumerationResult(
        target_url=URL,
        status="exposed",
        status_code=200,
        evidence=["One record"],
        users=[user],
    )
    analysis = AIAnalysis(
        summary="Public record",
        security_impact="Unknown",
        recommendations=["Review access"],
        limitations=["One endpoint"],
    )
    output = render(enumeration_result=result, ai_analysis=analysis)
    for item in (
        "ASTRA",
        URL,
        "EXPOSED",
        "HTTP 200",
        "One record",
        "sample",
        "[bold]Sam[/bold]",
        "Public record",
        "Unknown",
        "Review access",
        "One endpoint",
        "Duration",
    ):
        assert item in output
    assert "Errors" not in output


def test_tool_failure(render):
    error = "Timeout\x1b[2J"
    result = EnumerationResult(target_url=URL, status="error", error=error)
    output = render(enumeration_result=result, errors=[error])
    assert output.count("Timeout") == 1
    assert "\x1b" not in output
    assert "AI analysis unavailable" in output


def test_rejected_target(render):
    output = render(errors=["Invalid target"])
    assert "Invalid target" in output
    assert "No enumeration result" in output
    assert "NOT EXPOSED" not in output
