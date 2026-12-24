from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .user import DiscoveredUser


class EnumerationResult(BaseModel):
    """Findings from a WordPress user enumeration check."""

    target_url: str
    technique: str = "rest_api"
    status: Literal["exposed", "not_exposed", "inconclusive", "error"]
    status_code: int | None = None
    users: list[DiscoveredUser] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    error: str | None = None


class AIAnalysis(BaseModel):
    """Groq's interpretation of the findings."""

    summary: str
    security_impact: str
    recommendations: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class FinalReport(BaseModel):
    """Execution details, factual findings, and optional AI analysis."""

    target_url: str
    enumeration_result: EnumerationResult | None = None
    ai_analysis: AIAnalysis | None = None
    started_at: datetime
    completed_at: datetime
    duration_seconds: float
    errors: list[str] = Field(default_factory=list)
