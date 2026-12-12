"""Exchange and revoke Sign in with Apple tokens when the Apple key is configured."""

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

import jwt

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://appleid.apple.com/auth/token"
_REVOKE_URL = "https://appleid.apple.com/auth/revoke"


def _client_secret() -> str:
    settings = get_settings()
    now = int(time.time())
    return jwt.encode(
        {
            "iss": settings.apple_team_id,
            "iat": now,
            "exp": now + 3600,
            "aud": "https://appleid.apple.com",
            "sub": settings.apple_client_id,
        },
        settings.apple_private_key,
        algorithm="ES256",
        headers={"kid": settings.apple_key_id},
    )


def _post(url: str, fields: dict[str, str]) -> dict[str, object] | None:
    data = urllib.parse.urlencode(fields).encode()
    request = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            body = response.read().decode()
    except (urllib.error.URLError, TimeoutError, OSError):
        logger.warning("Apple token request failed")
        return None
    if not body:
        return {}
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def exchange_authorization_code(code: str) -> str | None:
    settings = get_settings()
    if not code or not settings.apple_revoke_enabled:
        return None
    try:
        secret = _client_secret()
    except Exception:
        logger.warning("Apple client secret could not be signed")
        return None
    payload = _post(
        _TOKEN_URL,
        {
            "client_id": settings.apple_client_id,
            "client_secret": secret,
            "code": code,
            "grant_type": "authorization_code",
        },
    )
    if not payload:
        return None
    refresh = payload.get("refresh_token")
    return refresh if isinstance(refresh, str) and refresh else None


def revoke_refresh_token(refresh_token: str) -> None:
    settings = get_settings()
    if not refresh_token or not settings.apple_revoke_enabled:
        return
    try:
        secret = _client_secret()
    except Exception:
        logger.warning("Apple client secret could not be signed")
        return
    _post(
        _REVOKE_URL,
        {
            "client_id": settings.apple_client_id,
            "client_secret": secret,
            "token": refresh_token,
            "token_type_hint": "refresh_token",
        },
    )
