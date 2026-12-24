import logging

from langchain_core.runnables import Runnable
from langchain_groq import ChatGroq

from src.config import GroqSettings
from src.schemas.result import AIAnalysis

logger = logging.getLogger(__name__)


def create_llm() -> ChatGroq:
    settings = GroqSettings()
    logger.info(
        "Loaded Groq settings (timeout=%s, retries=%d)",
        settings.llm_timeout,
        settings.llm_max_retries,
    )
    model = ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=settings.temperature,
        max_retries=settings.llm_max_retries,
        timeout=settings.llm_timeout,
    )
    logger.info("Initialized ChatGroq")
    return model


def create_analysis_llm() -> Runnable:
    model = create_llm().with_structured_output(AIAnalysis)
    logger.info("Configured structured AIAnalysis output")
    return model
