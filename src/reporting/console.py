"""Rich terminal output for completed Astra assessments."""

import json
import logging
from collections.abc import Sequence

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.schemas.result import AIAnalysis, FinalReport
from src.schemas.user import DiscoveredUser

logger = logging.getLogger(__name__)
console = Console()


def _plain(value: str) -> Text:
    """Keep external values literal and prevent terminal control sequences."""
    return Text("".join(c if c.isprintable() else " " for c in value))


def display_banner(target_url: str) -> None:
    console.print(
        Panel(
            Text.assemble(("Target  ", "bold"), _plain(target_url)),
            title="ASTRA | WordPress assessment",
            title_align="left",
            border_style="cyan",
        )
    )

    logger.info("Displayed report banner")


def display_users(users: Sequence[DiscoveredUser]) -> None:
    if not users:
        console.print("No user records returned.", style="dim")
        logger.info("Displayed empty user list")
        return
    table = Table(
        title=f"Discovered users ({len(users)})",
        title_justify="left",
        box=box.SIMPLE,
        header_style="bold cyan",
        expand=True,
    )
    table.add_column("ID", justify="right")
    table.add_column("Slug", overflow="fold")
    table.add_column("Display name", overflow="fold")
    table.add_column("Profile URL", overflow="fold")
    for user in users:
        table.add_row(
            str(user.user_id),
            _plain(user.slug),
            _plain(user.display_name or "-"),
            _plain(user.profile_url or "-"),
        )
    console.print(table)
    logger.info("Displayed %d users", len(users))


def _section(title: str, items: Sequence[str], style: str) -> None:
    if items:
        console.print(Text(title, style=style))
        for item in items:
            console.print(Text.assemble("  - ", _plain(item)))
        logger.info("Displayed %s (%d items)", title, len(items))


def display_ai_analysis(analysis: AIAnalysis | None) -> None:
    if analysis is None:
        console.print("AI analysis unavailable.", style="dim")
        logger.info("Displayed analysis unavailable notice")
        return
    console.rule("AI analysis", style="cyan")
    console.print(Text.assemble(("Summary  ", "bold"), _plain(analysis.summary)))
    console.print(
        Text.assemble(("Security impact  ", "bold"), _plain(analysis.security_impact))
    )
    logger.info("Displayed AI summary and security impact")
    _section("Recommendations", analysis.recommendations, "bold cyan")


def display_errors(errors: Sequence[str], limitations: Sequence[str] = ()) -> None:
    _section("Errors", errors, "bold red")
    _section("Limitations", limitations, "bold yellow")


def display_report(report: FinalReport) -> None:
    """Render factual observations separately from optional AI interpretation."""
    logger.info("Rendering console report")
    display_banner(report.target_url)
    result = report.enumeration_result
    errors = list(report.errors)
    if result is None:
        console.print("No enumeration result available.", style="yellow")
    else:
        status = result.status.replace("_", " ").upper()
        color = "red" if result.status in {"exposed", "error"} else "yellow"
        line = Text.assemble(
            _plain(result.technique.replace("_", " ").upper()),
            "  |  ",
            (status, f"bold {color}"),
        )
        if result.status_code is not None:
            line.append(f"  |  HTTP {result.status_code}")
        console.print(line)
        _section("Evidence", result.evidence, "bold cyan")
        display_users(result.users)
        if result.has_response_json:
            console.print("Response JSON", style="bold cyan")
            console.print(
                Text(json.dumps(result.response_json, indent=2, ensure_ascii=False))
            )
            logger.info("Displayed JSON response")
        if result.error and result.error not in errors:
            errors.append(result.error)

    logger.info("Displayed enumeration outcome")
    if report.simple_passwords is not None:
        console.print("Simple passwords", style="bold cyan")
        console.print(Text(json.dumps(report.simple_passwords, indent=2, ensure_ascii=False)))
    display_ai_analysis(report.ai_analysis)
    display_errors(errors, report.ai_analysis.limitations if report.ai_analysis else ())
    console.print(
        Text(
            f"Completed {report.completed_at.isoformat(timespec='seconds')}  |  "
            f"Duration {report.duration_seconds:.2f} s",
            style="dim",
        )
    )
    logger.info("Finished console report")
