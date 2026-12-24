import httpx
import pytest

from src.services.http_client import HTTPClient

TARGET_URL = "http://localhost:8080"


@pytest.fixture
def client():
    http_client = HTTPClient(
        target_url=TARGET_URL,
        timeout=10.0,
    )

    yield http_client

    http_client.close()


@pytest.mark.live
def test_wordpress_is_reachable(client):
    response = client.get(TARGET_URL)

    assert response.status_code == 200


def test_external_target_is_rejected(client):
    with pytest.raises(httpx.InvalidURL):
        client.validate_target("https://example.com")


def test_different_port_is_rejected(client):
    with pytest.raises(httpx.InvalidURL):
        client.validate_target("http://localhost:9090")


@pytest.mark.live
def test_user_endpoint_response(client):
    response = client.get(f"{TARGET_URL}/wp-json/wp/v2/users")

    assert response.status_code in {200, 401, 403}
    if response.status_code == 200:
        body = response.json()
        if isinstance(body, dict):
            assert body.get("code") == "rest_forbidden"
            assert body["data"]["status"] in (401, 403)
        else:
            assert isinstance(body, list)
