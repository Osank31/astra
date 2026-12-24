"""Application settings and independently loadable component settings."""

import logging
from pathlib import Path

import httpx
from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError

logger = logging.getLogger(__name__)


class _Environment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
        hide_input_in_errors=True,
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )


class LabSettings(_Environment):
    target_url: str = "http://localhost:8080"
    allowed_targets: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"],
        validation_alias=AliasChoices("ALLOWED_TARGETS", "ALLOWED_TARGET_HOSTS"),
    )
    request_timeout: float = Field(10.0, gt=0)

    @field_validator("target_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        try:
            url = httpx.URL(value)
        except httpx.InvalidURL as exc:
            raise ValueError("Invalid target URL") from exc
        if (
            url.scheme not in {"http", "https"}
            or url.host not in {"localhost", "127.0.0.1"}
            or url.userinfo
            or url.query
            or url.fragment
        ):
            raise ValueError(
                "Expected a local HTTP(S) target without credentials, query or fragment"
            )
        return value


class ReportSettings(_Environment):
    report_directory: Path = Field(
        Path("reports"),
        validation_alias=AliasChoices("REPORT_DIRECTORY", "REPORTS_DIR"),
    )


class LoggingSettings(_Environment):
    log_level: str = "INFO"

    @field_validator("log_level")
    @classmethod
    def validate_level(cls, value: str) -> str:
        level = value.upper()
        if level not in logging.getLevelNamesMapping():
            raise ValueError("Unknown logging level")
        return level


class GroqSettings(_Environment):
    groq_api_key: SecretStr = Field(
        validation_alias=AliasChoices("GROQ_API_KEY", "LLM_API_KEY"), min_length=1
    )
    groq_model: str = Field(
        "openai/gpt-oss-20b",
        validation_alias=AliasChoices("GROQ_MODEL", "LLM_MODEL"),
        min_length=1,
    )
    temperature: float = Field(
        0.0, validation_alias=AliasChoices("TEMPERATURE", "LLM_TEMPERATURE"), ge=0, le=2
    )
    llm_timeout: float = Field(30.0, gt=0)
    llm_max_retries: int = Field(
        2, validation_alias=AliasChoices("LLM_MAX_RETRIES", "MAX_RETRIES"), ge=0
    )

    @field_validator("groq_api_key")
    @classmethod
    def validate_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Groq API key cannot be blank")
        return value


class Settings(GroqSettings, LabSettings, ReportSettings, LoggingSettings):
    """All settings for a fully configured application."""


def get_settings() -> Settings:
    logger.info("Loading application settings")
    try:
        settings = Settings()
    except (ValueError, SettingsError) as exc:
        logger.error("Settings validation failed (%s)", type(exc).__name__)
        raise
    logger.info("Validated application settings")
    return settings
