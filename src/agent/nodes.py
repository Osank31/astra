import logging
from contextlib import closing
from datetime import datetime
from typing import Literal

import httpx
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError

from src.agent.prompts import build_analysis_prompt
from src.agent.state import AgentState
from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport
from src.services.http_client import HTTPClient
from src.services.llm import create_analysis_llm
from src.tools.rest_api import check_rest_api_exposure

logger = logging.getLogger(__name__)


class _LabSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    target_url: str = "http://localhost:8080"
    allowed_target_hosts: list[str] = ["localhost", "127.0.0.1"]
    request_timeout: float = Field(10, gt=0, allow_inf_nan=False)


def _lab_client(target: str) -> HTTPClient:
    settings = _LabSettings()
    logger.info("Loaded lab configuration")
    url = httpx.URL(target)
    if url.host not in settings.allowed_target_hosts or url.query or url.fragment:
        raise ValueError("Invalid lab target")
    logger.info("Passed host and URL checks")
    client = HTTPClient(settings.target_url, timeout=settings.request_timeout)
    try:
        client.validate_target(url)
    except Exception:
        client.close()
        raise
    return client


def validate_target_node(state: AgentState) -> dict:
    try:
        _lab_client(state["target_url"]).close()
    except (ValueError, httpx.InvalidURL, SettingsError):
        logger.warning("Target rejected or lab configuration invalid")
        return {
            "target_validated": False,
            "errors": ["Invalid target or lab configuration"],
        }
    logger.info("Target validated")
    return {"target_validated": True, "errors": []}


def route_after_validation(state: AgentState) -> Literal["enumeration", "finalize"]:
    route = "enumeration" if state.get("target_validated") is True else "finalize"
    logger.info("Validation route: %s", route)
    return route


def enumeration_node(state: AgentState) -> dict:
    if state.get("target_validated") is not True:
        logger.warning("Skipped enumeration: target not validated")
        return {"enumeration_result": None, "errors": ["Target was not validated"]}
    try:
        target = state["target_url"]
        with closing(_lab_client(target)) as client:
            logger.info("Starting REST API check")
            result = check_rest_api_exposure(target, client)
    except (
        ValueError,
        httpx.InvalidURL,
        httpx.HTTPError,
        SettingsError,
        OSError,
    ) as exc:
        logger.error("Enumeration failed (%s)", type(exc).__name__)
        return {
            "enumeration_result": None,
            "errors": [f"Enumeration failed ({type(exc).__name__})"],
        }
    error = result.error or ("Enumeration failed" if result.status == "error" else None)
    logger.info(
        "Enumeration complete: %s, %d evidence items",
        result.status,
        len(result.evidence),
    )
    return {"enumeration_result": result, "errors": [error] if error else []}


def _has_evidence(result: EnumerationResult) -> bool:
    return bool(
        result.status != "error"
        and (result.users or result.evidence or result.status_code is not None)
    )


def route_after_enumeration(state: AgentState) -> Literal["analysis", "finalize"]:
    result = state.get("enumeration_result")
    if result is not None and _has_evidence(result):
        route = "analysis"
    else:
        route = "finalize"
    logger.info("Enumeration route: %s", route)
    return route


def analysis_node(state: AgentState) -> dict:
    result = state.get("enumeration_result")
    if result is None or not _has_evidence(result):
        logger.warning("Skipped analysis: insufficient evidence")
        return {"ai_analysis": None, "errors": ["Insufficient evidence for analysis"]}
    try:
        messages = build_analysis_prompt(result)
        model = create_analysis_llm()
        logger.info("Requesting Groq analysis")
        response = model.invoke(messages)
        logger.info("Received Groq response")
        analysis = AIAnalysis.model_validate(response)
    except Exception as exc:  # noqa: BLE001 - optional AI must never block reporting
        logger.error("AI analysis failed (%s)", type(exc).__name__)
        # Provider exceptions may include credentials or raw website content.
        return {
            "ai_analysis": None,
            "errors": [f"AI analysis failed ({type(exc).__name__})"],
        }
    logger.info("Validated AI analysis")
    return {"ai_analysis": analysis, "errors": []}


def finalize_node(state: AgentState) -> dict:
    started = state["started_at"]
    completed = datetime.now(started.tzinfo)
    report = FinalReport(
        target_url=state["target_url"],
        enumeration_result=state.get("enumeration_result"),
        ai_analysis=state.get("ai_analysis"),
        started_at=started,
        completed_at=completed,
        duration_seconds=max(0.0, (completed - started).total_seconds()),
        errors=state.get("errors", []),
    )
    logger.info(
        "Finalized report (findings=%s, analysis=%s, errors=%d)",
        report.enumeration_result is not None,
        report.ai_analysis is not None,
        len(report.errors),
    )
    return {"final_report": report}
