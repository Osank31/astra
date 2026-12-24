import logging
from math import isfinite

import httpx

logger = logging.getLogger(__name__)


class HTTPClient:
    """Synchronous HTTP client restricted to one local test origin."""

    def __init__(
        self,
        target_url: str = "http://localhost:8080",
        timeout: float = 10.0,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be a positive, finite number of seconds")
        self._target = httpx.URL(target_url)
        self.validate_target(self._target)
        self._client = httpx.Client(
            timeout=timeout,
            trust_env=False,
            follow_redirects=True,
            max_redirects=5,
            event_hooks={"request": [self._check_request]},
            transport=transport,
        )

        logger.info("Initialized HTTP client (timeout=%s)", timeout)

    def validate_target(self, url: str | httpx.URL) -> None:
        """Reject invalid URLs and destinations outside the configured lab."""
        destination = httpx.URL(url)
        if (
            destination.scheme not in ("http", "https")
            or destination.host not in ("localhost", "127.0.0.1")
            or destination.userinfo
        ):
            logger.warning("Rejected invalid or nonlocal HTTP target")
            raise httpx.InvalidURL("Expected a local HTTP(S) URL without credentials")
        if (
            destination.scheme != self._target.scheme
            or destination.host != self._target.host
            or destination.port != self._target.port
        ):
            logger.warning("Rejected request outside authorized origin")
            raise httpx.InvalidURL("Destination is outside the authorized origin")

        logger.info("Validated HTTP origin")

    def _check_request(self, request: httpx.Request) -> None:
        # HTTPX runs this hook before sending each hop, including redirects.
        self.validate_target(request.url)

    def get(self, url: str) -> httpx.Response:
        """Fetch an absolute URL, preserving HTTP status codes and HTTPX errors."""
        self.validate_target(url)
        response = self._client.get(url)
        logger.info(
            "GET completed (HTTP %d, redirects=%d)",
            response.status_code,
            len(response.history),
        )
        return response

    def close(self) -> None:
        """Release pooled connections."""
        self._client.close()
        logger.info("Closed HTTP client")
