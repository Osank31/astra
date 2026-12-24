from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from src.agent import nodes
from src.main import app
from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport

URL = "http://localhost:8080"


@pytest.mark.parametrize(
    "args", [[], ["--target", URL], ["--target", "https://example.org"]]
)
def test_cli(args, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TARGET_URL", URL)
    monkeypatch.setenv("REPORT_DIRECTORY", "output")
    tool = Mock(
        return_value=EnumerationResult(
            target_url=URL, status="not_exposed", status_code=403
        )
    )
    model = Mock()
    model.return_value.invoke.return_value = AIAnalysis(
        summary="Access denied", security_impact="Unknown"
    )
    monkeypatch.setattr(nodes, "check_rest_api_exposure", tool)
    monkeypatch.setattr(nodes, "create_analysis_llm", model)
    result = CliRunner().invoke(app, args)
    assert "JSON report saved" in result.output
    (path,) = (tmp_path / "output").glob("*.json")
    report = FinalReport.model_validate_json(path.read_bytes())
    if report.target_url == URL:
        assert result.exit_code == 0
        assert report.ai_analysis.summary == "Access denied"
    else:
        assert result.exit_code == 1
        assert report.errors
        tool.assert_not_called()
        model.assert_not_called()
    assert report.target_url == (args[-1] if args else URL)
