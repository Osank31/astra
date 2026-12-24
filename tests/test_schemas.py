"""Synthetic model inputs only."""

import pytest
from pydantic import ValidationError

from src.schemas.result import AIAnalysis, EnumerationResult
from src.schemas.user import DiscoveredUser


@pytest.mark.parametrize(
    "schema,fields",
    [
        (
            DiscoveredUser,
            {"user_id": "invalid", "slug": "mock", "evidence_url": "mock"},
        ),
        (EnumerationResult, {"target_url": "mock", "status": "unknown"}),
        (AIAnalysis, {"summary": "mock"}),
    ],
)
def test_reject_invalid_data(schema, fields):
    with pytest.raises(ValidationError):
        schema.model_validate(fields)


def test_nested_serialization_and_independent_defaults():
    result = EnumerationResult(target_url="mock", status="exposed")
    result.users.append(DiscoveredUser(user_id=1, slug="mock", evidence_url="mock"))
    assert EnumerationResult.model_validate_json(result.model_dump_json()) == result
    assert EnumerationResult(target_url="mock", status="error").users == []
