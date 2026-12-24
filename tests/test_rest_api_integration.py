import httpx
import pytest
from rich import json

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


def test_wordpress_is_reachable(client):
    response = client.get(TARGET_URL)

    assert response.status_code == 200


def test_external_target_is_rejected(client):
    with pytest.raises(httpx.InvalidURL):
        client.validate_target("https://example.com")


def test_different_port_is_rejected(client):
    with pytest.raises(httpx.InvalidURL):
        client.validate_target("http://localhost:9090")
        
        
def test_user_endpoint_response(client):
    response = client.get(f"{TARGET_URL}/wp-json/wp/v2/users")

    result = "exposed" if response.status_code == 200 else "not exposed"
    print(f"\nHTTP {response.status_code}: {result}")

    try:
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    except ValueError:
        print("Response is not JSON. Raw body:")
        print(response.text)