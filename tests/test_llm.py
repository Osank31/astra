from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_groq import ChatGroq

from src.schemas.result import AIAnalysis
from src.services.llm import create_analysis_llm, create_llm


def test_model_settings(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_TEMPERATURE", "0.2")
    monkeypatch.setenv("MAX_RETRIES", "1")
    monkeypatch.setenv("REQUEST_TIMEOUT", "15")
    monkeypatch.setenv("LLM_TIMEOUT", "25")
    model = create_llm()
    assert model.groq_api_key.get_secret_value() == "test-key"
    assert model.model_name == "test-model"
    assert model.temperature == 0.2
    assert model.max_retries == 1
    assert model.request_timeout == 25


def test_structured_analysis(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    fields = {"summary": "Example", "security_impact": "Unknown"}

    def generate(self, messages, **kwargs):
        message = AIMessage(
            content="",
            tool_calls=[{"name": "AIAnalysis", "args": fields, "id": "call_1"}],
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    monkeypatch.setattr(ChatGroq, "_generate", generate)
    assert create_analysis_llm().invoke("Example") == AIAnalysis(**fields)
