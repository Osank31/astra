from datetime import datetime
from operator import add
from typing import Annotated, TypedDict

from src.schemas.result import AIAnalysis, EnumerationResult, FinalReport


class AgentState(TypedDict):
    """Shared workflow state. Nodes return only newly encountered errors."""

    target_url: str
    target_validated: bool
    enumeration_result: EnumerationResult | None
    ai_analysis: AIAnalysis | None
    final_report: FinalReport | None
    errors: Annotated[list[str], add]
    simple_passwords: dict | None
    started_at: datetime
