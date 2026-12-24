from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import LabSettings, ReportSettings, get_settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in [
        "GROQ_API_KEY",
        "LLM_API_KEY",
        "GROQ_MODEL",
        "LLM_MODEL",
        "TEMPERATURE",
        "LLM_TEMPERATURE",
        "REQUEST_TIMEOUT",
        "LLM_TIMEOUT",
        "MAX_RETRIES",
        "LLM_MAX_RETRIES",
        "LOG_LEVEL",
        "TARGET_URL",
        "ALLOWED_TARGETS",
        "ALLOWED_TARGET_HOSTS",
        "REPORT_DIRECTORY",
        "REPORTS_DIR",
    ]:
        monkeypatch.delenv(name, raising=False)


def test_defaults(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "private-value")
    settings = get_settings()
    assert "private-value" not in repr(settings)
    assert settings.temperature == 0
    assert settings.request_timeout == 10
    assert settings.llm_timeout == 30
    assert settings.llm_max_retries == 2
    assert settings.log_level == "INFO"
    assert settings.report_directory == Path("reports")


def test_no_credentials():
    with pytest.raises(ValidationError):
        get_settings()
    assert ReportSettings().report_directory == Path("reports")
    assert LabSettings().target_url == "http://localhost:8080"


def test_environment_overrides_file(monkeypatch):
    Path(".env").write_text(
        'LLM_API_KEY=legacy\nLLM_MODEL=old\nALLOWED_TARGET_HOSTS=["localhost"]\n'
        "REPORTS_DIR=exports\nLOG_LEVEL=debug\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GROQ_MODEL", "new")
    settings = get_settings()
    assert settings.groq_api_key.get_secret_value() == "legacy"
    assert settings.groq_model == "new"
    assert settings.allowed_targets == ["localhost"]
    assert settings.report_directory == Path("exports")
    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize(
    "name,value",
    [
        ("GROQ_API_KEY", "   "),
        ("REQUEST_TIMEOUT", "0"),
        ("LLM_TIMEOUT", "inf"),
        ("TEMPERATURE", "3"),
        ("LLM_MAX_RETRIES", "-1"),
        ("LOG_LEVEL", "bad"),
        ("TARGET_URL", "https://example.org"),
    ],
)
def test_invalid_settings(monkeypatch, name, value):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        get_settings()
