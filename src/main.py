"""Command-line entry point for Astra."""

import logging
from typing import Annotated

import typer
from pydantic import ValidationError
from pydantic_settings import SettingsError

from src.agent.graph import run_agent
from src.config import LabSettings, ReportSettings
from src.logging_config import configure_logging
from src.reporting.console import display_report
from src.reporting.json_report import save_report
from src.schemas.result import FinalReport

logger = logging.getLogger("src.main")
app = typer.Typer(add_completion=False, pretty_exceptions_show_locals=False)


def run(target: str | None = None) -> FinalReport:
    """Run one assessment. The graph owns HTTP and optional Groq initialization."""
    configure_logging()
    logger.info("Parsed command line")
    lab = LabSettings()
    directory = ReportSettings().report_directory
    logger.info("Loaded target and report settings")
    report = run_agent(lab.target_url if target is None else target)
    logger.info("Received final report")
    display_report(report)
    path = save_report(report, directory)
    typer.echo(f"JSON report saved to {path}")
    logger.info("Finished CLI reporting")
    return report


@app.command()
def main(
    target: Annotated[
        str | None,
        typer.Option("--target", help="Local lab URL. Defaults to TARGET_URL."),
    ] = None,
) -> None:
    """Assess a local WordPress installation and save the report as JSON."""
    try:
        report = run(target)
    except (ValidationError, SettingsError) as exc:
        logger.error("Configuration error (%s)", type(exc).__name__)
        typer.echo(
            "Invalid configuration. Check your environment and .env file.", err=True
        )
        raise typer.Exit(2) from exc
    except OSError as exc:
        logger.error("Report output failed (%s)", type(exc).__name__)
        typer.echo(
            "Could not write the report. Check REPORT_DIRECTORY and permissions.",
            err=True,
        )
        raise typer.Exit(1) from exc
    if report.errors:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
