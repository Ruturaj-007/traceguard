import secrets
from fastapi import Header
from app.config import settings
from app.exceptions import InvalidApiKeyError


def verify_api_key(x_api_key: str = Header(...)) -> str:
    """Verify the API key from the request header."""
    if not settings.api_key or not secrets.compare_digest(
        x_api_key.encode(), settings.api_key.encode()
    ):
        raise InvalidApiKeyError()
    return x_api_key