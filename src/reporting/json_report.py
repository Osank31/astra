"""Save completed Astra reports as UTF-8 JSON."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic_settings import BaseSettings, SettingsConfigDict

from src.schemas.result import FinalReport

logger = logging.getLogger(__name__)


class _ReportSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    reports_dir: Path = Path("reports")


def generate_filename(started_at: datetime) -> str:
    """Use the execution start time and distinguish repeated exports."""
    filename = f"astra_{started_at:%Y%m%dT%H%M%S%f%z}_{uuid4().hex}.json"
    logger.info("Generated report filename %s", filename)
    return filename


def serialize_report(report: FinalReport) -> dict[str, Any]:
    """Return JSON-compatible data, including ISO 8601 timestamps."""
    data = report.model_dump(mode="json")
    logger.info("Serialized final report")
    return data


def save_report(report: FinalReport, reports_dir: str | Path | None = None) -> Path:
    """Write a new report under REPORTS_DIR unless a directory is supplied."""
    directory = (
        Path(reports_dir) if reports_dir is not None else _ReportSettings().reports_dir
    )
    logger.info("Selected reports directory")
    data = json.dumps(
        serialize_report(report), ensure_ascii=False, indent=2, allow_nan=False
    )
    logger.info("Encoded JSON report")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        logger.info("Reports directory ready")
        path = directory / generate_filename(report.started_at)
        with path.open("x", encoding="utf-8") as output:
            output.write(data + "\n")
    except OSError as exc:
        logger.error("Report export failed (%s)", type(exc).__name__)
        raise
    logger.info("Saved JSON report %s", path.name)
    return path
