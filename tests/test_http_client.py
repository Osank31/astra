import httpx
import pytest

from src.services.http_client import HTTPClient

ORIGIN = "http://localhost:8080"


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="Timeout"):
        HTTPClient(timeout=timeout)


@pytest.mark.parametrize("url", ["invalid", "https://example.org", "ftp://localhost"])
def test_invalid_configuration(url):
    with pytest.raises(httpx.InvalidURL):
        HTTPClient(url)


@pytest.mark.parametrize(
    "destination",
    [
        "http://example.org",
        "http://localhost:8081",
        "https://localhost:8080",
        "http://127.0.0.1:8080",
        "http://user@localhost:8080",
    ],
)
def test_blocked_before_transport(destination):
    seen = []

    def respond(request):
        seen.append(str(request.url))
        return httpx.Response(302, headers={"Location": destination})

    client = HTTPClient(transport=httpx.MockTransport(respond))
    try:
        with pytest.raises(httpx.InvalidURL):
            client.get(destination)
        with pytest.raises(httpx.InvalidURL):
            client.get(ORIGIN + "/start")
        assert seen == [ORIGIN + "/start"]
    finally:
        client.close()


def test_local_redirect_preserves_response():
    def respond(request):
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "/end"})
        return httpx.Response(403)

    client = HTTPClient(transport=httpx.MockTransport(respond))
    try:
        response = client.get(ORIGIN + "/start")
        assert response.url.path == "/end"
        assert response.status_code == 403
    finally:
        client.close()
    with pytest.raises(RuntimeError):
        client.get(ORIGIN)


@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_errors_remain_distinguishable(failure):
    def respond(request):
        assert request.extensions["timeout"]["read"] == 2
        raise failure("test failure", request=request)

    client = HTTPClient(timeout=2, transport=httpx.MockTransport(respond))
    try:
        with pytest.raises(failure):
            client.get(ORIGIN)
    finally:
        client.close()
