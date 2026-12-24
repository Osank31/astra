from contextlib import closing
from datetime import datetime
from typing import Literal

import httpx
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError

from src.agent.prompts import build_analysis_prompt
from src.agent.state import AgentState
from src.schemas.result import AIAnalysis, FinalReport
from src.services.http_client import HTTPClient
from src.services.llm import create_analysis_llm
from src.tools.rest_api import check_rest_api_exposure


class _LabSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    target_url: str = "http://localhost:8080"
    allowed_target_hosts: list[str] = ["localhost", "127.0.0.1"]
    request_timeout: float = Field(10, gt=0, allow_inf_nan=False)


def _lab_client(target: str) -> HTTPClient:
    settings = _LabSettings()
    url = httpx.URL(target)
    if url.host not in settings.allowed_target_hosts or url.query or url.fragment:
        raise ValueError("Invalid lab target")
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
        return {
            "target_validated": False,
            "errors": ["Invalid target or lab configuration"],
        }
    return {"target_validated": True, "errors": []}


def route_after_validation(state: AgentState) -> Literal["enumeration", "finalize"]:
    return "enumeration" if state.get("target_validated") is True else "finalize"


def enumeration_node(state: AgentState) -> dict:
    if state.get("target_validated") is not True:
        return {"enumeration_result": None, "errors": ["Target was not validated"]}
    try:
        target = state["target_url"]
        with closing(_lab_client(target)) as client:
            result = check_rest_api_exposure(target, client)
    except (
        ValueError,
        httpx.InvalidURL,
        httpx.HTTPError,
        SettingsError,
        OSError,
    ) as exc:
        return {
            "enumeration_result": None,
            "errors": [f"Enumeration failed ({type(exc).__name__})"],
        }
    error = result.error or ("Enumeration failed" if result.status == "error" else None)
    return {"enumeration_result": result, "errors": [error] if error else []}


def route_after_enumeration(state: AgentState) -> Literal["analysis", "finalize"]:
    result = state.get("enumeration_result")
    if (
        result
        and result.status != "error"
        and (result.users or result.evidence or result.status_code is not None)
    ):
        return "analysis"
    return "finalize"


def analysis_node(state: AgentState) -> dict:
    result = state.get("enumeration_result")
    if result is None or route_after_enumeration(state) == "finalize":
        return {"ai_analysis": None, "errors": ["Insufficient evidence for analysis"]}
    try:
        messages = build_analysis_prompt(result)
        response = create_analysis_llm().invoke(messages)
        analysis = AIAnalysis.model_validate(response)
    except Exception as exc:  # noqa: BLE001 - optional AI must never block reporting
        # Provider exceptions may include credentials or raw website content.
        return {
            "ai_analysis": None,
            "errors": [f"AI analysis failed ({type(exc).__name__})"],
        }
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
    return {"final_report": report}
