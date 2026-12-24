import logging
import sys
from typing import Any, Literal

import httpx
from pydantic import ValidationError

from src.schemas.result import EnumerationResult
from src.schemas.user import DiscoveredUser
from src.services.http_client import HTTPClient

USERS_PATH = "/wp-json/wp/v2/users"

logger = logging.getLogger(__name__)


def validate_response(response: httpx.Response) -> bool:
    """Check for a 200 response containing a JSON list of objects."""
    if response.status_code != 200:
        return False

    try:
        data = response.json()
    except ValueError:
        return False

    if not isinstance(data, list):
        return False

    return all(isinstance(item, dict) for item in data)


def parse_user_response(
    records: list[dict[str, Any]],
    evidence_url: str,
) -> list[DiscoveredUser]:
    """Convert WordPress user records, skipping invalid and duplicate ones."""
    users: dict[int, DiscoveredUser] = {}

    for record in records:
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
        except ValidationError as error:
            logger.warning("Skipped invalid record %r: %s", record, error)
            continue

        # The schema allows these values, but they do not identify a user.
        if user.user_id <= 0 or not user.slug.strip():
            logger.warning("Skipped record without a usable id or slug: %r", record)
            continue

        if user.user_id in users:
            logger.warning("Skipped duplicate user id %s", user.user_id)
            continue

        logger.info("Parsed DiscoveredUser:\n%s", user.model_dump_json(indent=2))
        users[user.user_id] = user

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
    logger.info("EnumerationResult:\n%s", result.model_dump_json(indent=2))
    return result


def handle_http_error(
    target_url: str,
    error: Exception,
) -> EnumerationResult:
    logger.error("Request failed: %r", error)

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

    logger.info("GET %s", endpoint)

    try:
        response = client.get(endpoint)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        # InvalidURL is not a subclass of HTTPError, so list both.
        return handle_http_error(target_url, error)

    status_code = response.status_code
    logger.info("HTTP %s from %s", status_code, response.url)
    logger.info("Response body:\n%s", response.text)

    if status_code != 200:
        return build_result(
            target_url=target_url,
            status="not_exposed",
            status_code=status_code,
            evidence=[f"Endpoint returned HTTP {status_code}"],
        )

    if not validate_response(response):
        return build_result(
            target_url=target_url,
            status="inconclusive",
            status_code=status_code,
            evidence=["Unexpected response format"],
        )

    records = response.json()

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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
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
    main()