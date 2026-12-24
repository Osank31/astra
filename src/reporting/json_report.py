"""Save completed Astra reports as UTF-8 JSON."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic_settings import BaseSettings, SettingsConfigDict

from src.schemas.result import FinalReport


class _ReportSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    reports_dir: Path = Path("reports")


def generate_filename(started_at: datetime) -> str:
    """Use the execution start time and distinguish repeated exports."""
    return f"astra_{started_at:%Y%m%dT%H%M%S%f%z}_{uuid4().hex}.json"


def serialize_report(report: FinalReport) -> dict[str, Any]:
    """Return JSON-compatible data, including ISO 8601 timestamps."""
    return report.model_dump(mode="json")


def save_report(report: FinalReport, reports_dir: str | Path | None = None) -> Path:
    """Write a new report under REPORTS_DIR unless a directory is supplied."""
    directory = (
        Path(reports_dir) if reports_dir is not None else _ReportSettings().reports_dir
    )
    data = json.dumps(
        serialize_report(report), ensure_ascii=False, indent=2, allow_nan=False
    )
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / generate_filename(report.started_at)
    with path.open("x", encoding="utf-8") as output:
        output.write(data + "\n")
    return path
