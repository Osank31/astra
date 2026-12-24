from langchain_core.runnables import Runnable
from langchain_groq import ChatGroq
from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.schemas.result import AIAnalysis


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    groq_api_key: SecretStr = Field(
        validation_alias=AliasChoices("LLM_API_KEY", "GROQ_API_KEY"), min_length=1
    )
    model_name: str = Field(
        "openai/gpt-oss-20b", validation_alias="LLM_MODEL", min_length=1
    )
    temperature: float = Field(0.1, validation_alias="LLM_TEMPERATURE", ge=0, le=2)
    max_retries: int = Field(2, ge=0)
    timeout: float = Field(
        10, validation_alias="REQUEST_TIMEOUT", gt=0, allow_inf_nan=False
    )


def create_llm() -> ChatGroq:
    settings = LLMSettings()
    return ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.model_name,
        temperature=settings.temperature,
        max_retries=settings.max_retries,
        timeout=settings.timeout,
    )


def create_analysis_llm() -> Runnable:
    return create_llm().with_structured_output(AIAnalysis)
