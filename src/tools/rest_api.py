import logging
import sys
from typing import Any, Literal

import httpx
from pydantic import ValidationError

from src.logging_config import configure_logging
from src.schemas.result import EnumerationResult
from src.schemas.user import DiscoveredUser
from src.services.http_client import HTTPClient

USERS_PATH = "/wp-json/wp/v2/users"
_NO_JSON = object()

logger = logging.getLogger(__name__)


def validate_response(response: httpx.Response) -> bool:
    """Check for a 200 response containing a JSON list of objects."""
    if response.status_code != 200:
        logger.warning("Unexpected HTTP status %d", response.status_code)
        return False

    return _is_record_list(_decode_body(response))


def _decode_body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        logger.warning("Response is not valid JSON")
        return _NO_JSON


def _is_record_list(data: Any) -> bool:
    if not isinstance(data, list):
        logger.warning("Expected a JSON list")
        return False

    valid = all(isinstance(item, dict) for item in data)
    logger.info("Checked response structure (valid=%s, records=%d)", valid, len(data))
    return valid


def parse_user_response(
    records: list[dict[str, Any]],
    evidence_url: str,
) -> list[DiscoveredUser]:
    """Convert WordPress user records, skipping invalid and duplicate ones."""
    users: dict[int, DiscoveredUser] = {}

    for index, record in enumerate(records):
        try:
            # Strict mode rejects coercions such as "1" or True becoming an ID.
            user = DiscoveredUser.model_validate(
                {
                    "user_id": record.get("id"),
                    "slug": record.get("slug"),
                    "display_name": record.get("name"),
                    "profile_url": record.get("link"),
                    "evidence_url": evidence_url,
                },
                strict=True,
            )
        except ValidationError:
            logger.warning("Skipped invalid record at index %d", index)
            continue

        # The schema allows these values, but they do not identify a user.
        if user.user_id <= 0 or not user.slug.strip():
            logger.warning(
                "Skipped record without a usable id or slug at index %d", index
            )
            continue

        if user.user_id in users:
            logger.warning("Skipped duplicate record at index %d", index)
            continue

        users[user.user_id] = user
        logger.info("Parsed user record at index %d", index)

    logger.info("Parsed %d unique users from %d records", len(users), len(records))
    return list(users.values())


def build_result(
    target_url: str,
    status: Literal["exposed", "not_exposed", "inconclusive", "error"],
    status_code: int | None = None,
    users: list[DiscoveredUser] | None = None,
    evidence: list[str] | None = None,
    error: str | None = None,
) -> EnumerationResult:
    result = EnumerationResult(
        target_url=target_url,
        technique="rest_api",
        status=status,
        status_code=status_code,
        users=users if users is not None else [],
        evidence=evidence if evidence is not None else [],
        error=error,
    )
    logger.info(
        "Built enumeration result (status=%s, users=%d)",
        result.status,
        len(result.users),
    )
    return result


def handle_http_error(
    target_url: str,
    error: Exception,
) -> EnumerationResult:
    logger.error("Request failed (%s)", type(error).__name__)

    if isinstance(error, httpx.TimeoutException):
        message = "Request timed out"
    elif isinstance(error, httpx.ConnectError):
        message = "Could not connect to the target"
    elif isinstance(error, httpx.InvalidURL):
        message = "Invalid or unauthorized target URL"
    elif isinstance(error, httpx.TooManyRedirects):
        message = "Too many HTTP redirects"
    else:
        message = str(error) or type(error).__name__

    return build_result(
        target_url=target_url,
        status="error",
        error=message,
    )


def check_rest_api_exposure(
    target_url: str,
    client: HTTPClient,
) -> EnumerationResult:
    """Check whether the REST API discloses users without authentication."""
    endpoint = target_url.rstrip("/") + USERS_PATH

    logger.info("Requesting REST API users endpoint")

    try:
        response = client.get(endpoint)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        # InvalidURL is not a subclass of HTTPError, so list both.
        return handle_http_error(target_url, error)

    logger.info("REST API returned HTTP %d", response.status_code)
    body = _decode_body(response)
    result = _classify_response(target_url, response, body)
    if body is not _NO_JSON:
        result.response_json = body
        result.has_response_json = True
        logger.info("Captured JSON response for analysis and reporting")
    return result


def _classify_response(
    target_url: str, response: httpx.Response, records: Any
) -> EnumerationResult:
    status_code = response.status_code

    if status_code != 200:
        if status_code >= 500:
            logger.error("REST API server error (HTTP %d)", status_code)
            return build_result(
                target_url=target_url,
                status="error",
                status_code=status_code,
                evidence=[f"Endpoint returned HTTP {status_code}"],
                error=f"Server error (HTTP {status_code})",
            )
        status = "not_exposed" if status_code in (401, 403) else "inconclusive"
        return build_result(
            target_url=target_url,
            status=status,
            status_code=status_code,
            evidence=[f"Endpoint returned HTTP {status_code}"],
        )

    # Some WordPress installations return an authorization error inside HTTP 200.
    if isinstance(records, dict) and records.get("code") == "rest_forbidden":
        details = records.get("data")
        denial = details.get("status") if isinstance(details, dict) else None
        if denial in (401, 403):
            logger.info("WordPress denied access (HTTP 200, rest_forbidden %d)", denial)
            return build_result(
                target_url=target_url,
                status="not_exposed",
                status_code=status_code,
                evidence=[
                    f"HTTP 200 body contained WordPress rest_forbidden (status {denial})",
                    "WordPress denied unauthenticated access to the users endpoint.",
                ],
            )

    if not _is_record_list(records):
        return build_result(
            target_url=target_url,
            status="inconclusive",
            status_code=status_code,
            evidence=["Unexpected response format"],
        )

    logger.info("Decoded %d records", len(records))

    if not records:
        return build_result(
            target_url=target_url,
            status="not_exposed",
            status_code=status_code,
            evidence=["Endpoint returned an empty user list"],
        )

    # response.url is the final URL after any redirects.
    users = parse_user_response(records, str(response.url))
    evidence = [f"Response contains {len(records)} JSON objects"]

    skipped = len(records) - len(users)
    if skipped:
        evidence.append(f"Skipped {skipped} invalid or duplicate records")

    if not users:
        return build_result(
            target_url=target_url,
            status="inconclusive",
            status_code=status_code,
            evidence=evidence + ["No valid user records found"],
        )

    evidence.append(f"Unauthenticated request disclosed {len(users)} users")

    return build_result(
        target_url=target_url,
        status="exposed",
        status_code=status_code,
        users=users,
        evidence=evidence,
    )


def main() -> None:
    """Run the check by hand: python -m <module path> [target_url]."""
    configure_logging()
    target_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"

    try:
        client = HTTPClient(target_url=target_url)
    except (httpx.InvalidURL, ValueError) as error:
        handle_http_error(target_url, error)
        return

    try:
        check_rest_api_exposure(target_url, client)
    finally:
        client.close()


if __name__ == "__main__":
    logger = logging.getLogger("src.tools.rest_api")
    main()
