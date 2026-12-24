"""Synthetic reports are saved only to pytest temporary directories."""

import json
from datetime import UTC, datetime, timedelta

from src.reporting.console import display_report
from src.reporting.json_report import save_report
from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport
from src.schemas.user import DiscoveredUser


def test_complete_mock_report(tmp_path, capsys):
    now = datetime.now(UTC)
    url = "https://mock.invalid"
    report = FinalReport(
        target_url=url,
        started_at=now,
        completed_at=now + timedelta(seconds=2),
        duration_seconds=2,
        errors=["Mock warning"],
        enumeration_result=EnumerationResult(
            target_url=url,
            status="exposed",
            status_code=200,
            evidence=["Synthetic evidence"],
            users=[DiscoveredUser(user_id=1, slug="mock-user", evidence_url=url)],
        ),
        ai_analysis=AIAnalysis(
            summary="Mock analysis",
            security_impact="Mock impact",
            recommendations=["Mock action"],
            limitations=["Synthetic only"],
        ),
    )
    original = report.model_copy(deep=True)
    display_report(report)
    output = capsys.readouterr().out
    data = json.loads(save_report(report, tmp_path).read_text(encoding="utf-8"))
    assert data == original.model_dump(mode="json")
    for value in [
        "mock-user",
        "Synthetic evidence",
        "Mock analysis",
        "Mock impact",
        "Mock action",
        "Synthetic only",
        "Mock warning",
        "2.00 s",
    ]:
        assert value in output
    assert report == original
