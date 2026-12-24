from contextlib import closing

import httpx
import pytest
import respx

from src.services.http_client import HTTPClient
from src.tools.rest_api import (
    build_result,
    check_rest_api_exposure,
    handle_http_error,
    validate_response,
)

TARGET_URL = "http://localhost:8080"


@pytest.mark.parametrize("denial", [401, 403])
def test_wordpress_denial_inside_http_success(denial):
    body = {
        "code": "rest_forbidden",
        "message": "Authentication is required.",
        "data": {"status": denial},
    }
    with respx.mock(assert_all_mocked=True) as router, closing(HTTPClient()) as client:
        router.get(TARGET_URL + "/wp-json/wp/v2/users").respond(
            200, json=body, headers={"Content-Type": "text/html; charset=UTF-8"}
        )
        result = check_rest_api_exposure(TARGET_URL, client)
    assert result.status == "not_exposed"
    assert result.status_code == 200
    assert result.users == []
    assert result.error is None
    assert any(
        "rest_forbidden" in item and str(denial) in item for item in result.evidence
    )


@pytest.mark.parametrize(
    "payload,status,slugs",
    [
        ([], "not_exposed", []),
        ({"error": "mock"}, "inconclusive", []),
        ({"code": "rest_forbidden", "data": None}, "inconclusive", []),
        ({"code": "rest_forbidden", "data": {"status": 500}}, "inconclusive", []),
        ({"code": "other", "data": {"status": 401}}, "inconclusive", []),
        ([{"id": True, "slug": "mock-invalid"}], "inconclusive", []),
        (
            [
                {"id": 7, "slug": "mock-user"},
                {"id": 7, "slug": "mock-duplicate"},
                {"id": 8, "slug": " "},
            ],
            "exposed",
            ["mock-user"],
        ),
    ],
)
def test_synthetic_responses(payload, status, slugs):
    endpoint = TARGET_URL + "/wp-json/wp/v2/users"
    with respx.mock(assert_all_mocked=True) as router, closing(HTTPClient()) as client:
        route = router.get(endpoint).respond(200, json=payload)
        result = check_rest_api_exposure(TARGET_URL, client)
    assert route.call_count == 1
    assert result.status == status
    assert [user.slug for user in result.users] == slugs
    assert all(user.evidence_url == endpoint for user in result.users)
    assert result.evidence


# ----------------------------------------
# Response validation tests
# ----------------------------------------


def test_validate_empty_json_list():
    response = httpx.Response(200, json=[])
    assert validate_response(response) is True


def test_validate_invalid_json():
    response = httpx.Response(200, text="Invalid JSON")
    assert validate_response(response) is False


def test_validate_html_response():
    response = httpx.Response(200, text="<html></html>")
    assert validate_response(response) is False


def test_validate_json_dictionary():
    response = httpx.Response(200, json={"message": "error"})
    assert validate_response(response) is False


def test_validate_invalid_list_elements():
    response = httpx.Response(200, json=[1, 2, 3])
    assert validate_response(response) is False


@pytest.mark.parametrize("status_code", [401, 403, 404, 500])
def test_validate_unsuccessful_status(status_code):
    response = httpx.Response(status_code, json=[])
    assert validate_response(response) is False


# ----------------------------------------
# Result construction tests
# ----------------------------------------


def test_build_result():
    result = build_result(
        target_url=TARGET_URL,
        status="inconclusive",
        status_code=200,
    )

    assert result.target_url == TARGET_URL
    assert result.technique == "rest_api"
    assert result.status == "inconclusive"
    assert result.status_code == 200
    assert result.users == []
    assert result.evidence == []
    assert result.error is None


def test_build_error_result():
    result = build_result(
        target_url=TARGET_URL,
        status="error",
        error="Connection failed",
    )

    assert result.status == "error"
    assert result.error == "Connection failed"


# ----------------------------------------
# HTTP error handling tests
# ----------------------------------------


@pytest.mark.parametrize(
    "exception, expected_message",
    [
        (
            httpx.TimeoutException("Timeout"),
            "Request timed out",
        ),
        (
            httpx.ConnectError("Connection refused"),
            "Could not connect to the target",
        ),
        (
            httpx.InvalidURL("Invalid URL"),
            "Invalid or unauthorized target URL",
        ),
        (
            httpx.TooManyRedirects("Redirect limit"),
            "Too many HTTP redirects",
        ),
    ],
)
def test_handle_http_error(exception, expected_message):
    result = handle_http_error(TARGET_URL, exception)

    assert result.status == "error"
    assert result.error == expected_message
    assert result.users == []


# ----------------------------------------
# HTTP response classification tests
# ----------------------------------------


@pytest.mark.parametrize(
    "status_code, expected_status",
    [
        (401, "not_exposed"),
        (403, "not_exposed"),
        (404, "inconclusive"),
        (429, "inconclusive"),
        (500, "error"),
        (503, "error"),
    ],
)
def test_http_status_classification(
    status_code,
    expected_status,
):
    def handler(request):
        return httpx.Response(status_code, json={})

    client = HTTPClient(
        target_url=TARGET_URL,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = check_rest_api_exposure(TARGET_URL, client)

        assert result.status == expected_status
        assert result.status_code == status_code
        assert result.users == []
    finally:
        client.close()


def test_connection_failure():
    def handler(request):
        raise httpx.ConnectError("Connection refused")

    client = HTTPClient(
        target_url=TARGET_URL,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = check_rest_api_exposure(TARGET_URL, client)

        assert result.status == "error"
        assert result.error == "Could not connect to the target"
    finally:
        client.close()
