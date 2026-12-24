from pydantic import BaseModel


class DiscoveredUser(BaseModel):
    """Public WordPress user information and the URL where it was found."""

    user_id: int
    slug: str
    display_name: str | None = None
    profile_url: str | None = None
    evidence_url: str
