import json
from datetime import UTC, datetime

from src.reporting.json_report import save_report, serialize_report
from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport


def test_save_report(tmp_path, monkeypatch):
    directory = tmp_path / "nested" / "reports"
    monkeypatch.setenv("REPORTS_DIR", str(directory))
    start = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    url = "http://localhost:8080"
    report = FinalReport(
        target_url=url,
        started_at=start,
        completed_at=start,
        duration_seconds=0,
        enumeration_result=EnumerationResult(
            target_url=url, status="inconclusive", evidence=["Café"]
        ),
        ai_analysis=AIAnalysis(summary="Incomplete", security_impact="Unknown"),
    )
    original = report.model_copy(deep=True)
    first = save_report(report)
    second = save_report(report)
    assert first != second
    assert first.parent == second.parent == directory
    assert first.name.startswith("astra_20260102T030405")
    assert first.suffix == ".json"
    assert first.read_bytes() == second.read_bytes()
    data = first.read_text(encoding="utf-8")
    assert "Café" in data
    assert json.loads(data) == serialize_report(report)
    assert FinalReport.model_validate_json(data) == original == report


def test_save_partial_report(tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path / "unused"))
    now = datetime.now(UTC)
    report = FinalReport(
        target_url="invalid",
        started_at=now,
        completed_at=now,
        duration_seconds=0,
        errors=["Invalid target"],
    )
    path = save_report(report, tmp_path)
    assert path.parent == tmp_path
    assert FinalReport.model_validate_json(path.read_bytes()) == report
