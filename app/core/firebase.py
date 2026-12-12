"""Firebase Admin token checks for Google, Apple, and email sign-in."""

import logging
from dataclasses import dataclass

import firebase_admin
from firebase_admin import auth, credentials
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.core.config import get_settings
from app.core.exceptions import AppError, unauthorized
from app.models.user import AuthProvider

logger = logging.getLogger(__name__)

# Web client (type 3) for gutdaily-31d00. The phone sends this token directly
# because exchanging it for a Firebase token on the device can hang.
_GOOGLE_WEB_CLIENT_ID = (
    "946765419855-3eb9j9oom9b75c02krgu42fr8b3a8vbk.apps.googleusercontent.com"
)


class _TimedRequest(google_requests.Request):
    def __call__(self, url, method="GET", body=None, headers=None, timeout=None, **kwargs):
        return super().__call__(
            url,
            method=method,
            body=body,
            headers=headers,
            timeout=8 if timeout is None else timeout,
            **kwargs,
        )


@dataclass(frozen=True, slots=True)
class FirebaseIdentity:
    uid: str
    email: str | None
    email_verified: bool
    name: str | None
    sign_in_provider: str


def verify_firebase_id_token(id_token: str) -> FirebaseIdentity:
    _ensure_app()
    try:
        decoded = auth.verify_id_token(id_token, check_revoked=True)
    except Exception as exc:
        logger.warning("Firebase token was rejected (%s)", type(exc).__name__)
        raise unauthorized("Invalid Firebase token") from exc

    firebase_claims = decoded.get("firebase") or {}
    identities = firebase_claims.get("identities") or {}
    email = decoded.get("email")
    if not isinstance(email, str) or not email.strip():
        identity_emails = identities.get("email") or []
        email = identity_emails[0] if identity_emails else None
    if isinstance(email, str):
        email = email.strip().lower()
    name = decoded.get("name")
    provider = firebase_claims.get("sign_in_provider")
    uid = decoded.get("uid") or decoded.get("sub")
    if not isinstance(uid, str) or not isinstance(provider, str):
        raise unauthorized("Invalid Firebase token")
    return FirebaseIdentity(
        uid=uid,
        email=email,
        email_verified=bool(decoded.get("email_verified")),
        name=name.strip() if isinstance(name, str) and name.strip() else None,
        sign_in_provider=provider,
    )


def verify_google_id_token(token: str) -> FirebaseIdentity:
    """Validate a Google Sign-In ID token from the Android/iOS account picker."""

    try:
        info = google_id_token.verify_oauth2_token(
            token,
            _TimedRequest(),
            audience=_GOOGLE_WEB_CLIENT_ID,
        )
    except Exception as exc:
        logger.warning("Google token was rejected (%s)", type(exc).__name__)
        raise unauthorized("Invalid Firebase token") from exc

    issuer = info.get("iss")
    if issuer not in {"accounts.google.com", "https://accounts.google.com"}:
        raise unauthorized("Invalid Firebase token")
    subject = info.get("sub")
    if not isinstance(subject, str) or not subject:
        raise unauthorized("Invalid Firebase token")
    email = info.get("email")
    email = email.strip().lower() if isinstance(email, str) and email.strip() else None
    verified = info.get("email_verified")
    name = info.get("name")
    return FirebaseIdentity(
        uid=subject,
        email=email,
        email_verified=verified is True or verified == "true",
        name=name.strip() if isinstance(name, str) and name.strip() else None,
        sign_in_provider="google.com",
    )


def provider_from_firebase(sign_in_provider: str) -> AuthProvider:
    if sign_in_provider == "google.com":
        return AuthProvider.GOOGLE
    if sign_in_provider == "apple.com":
        return AuthProvider.APPLE
    if sign_in_provider in {"password", "emailLink", "email"}:
        return AuthProvider.EMAIL
    raise AppError(400, "This Firebase sign-in provider is not supported", "unsupported_provider")


def delete_firebase_user(uid: str | None) -> None:
    """Remove the Firebase account. Missing users and a missing key are ignored."""

    if not uid or not get_settings().firebase_enabled:
        return
    try:
        _ensure_app()
        auth.delete_user(uid)
    except auth.UserNotFoundError:
        return
    except Exception:
        logger.warning("Firebase account delete failed")


def _ensure_app() -> None:
    settings = get_settings()
    if not settings.firebase_enabled:
        raise AppError(503, "Firebase is not configured", "firebase_not_configured")
    try:
        firebase_admin.get_app()
        return
    except ValueError:
        pass
    firebase_admin.initialize_app(credentials.Certificate(_certificate()))


def _certificate() -> dict[str, str]:
    settings = get_settings()
    return {
        "type": settings.firebase_type or "service_account",
        "project_id": settings.firebase_project_id,
        "private_key_id": settings.firebase_private_key_id,
        "private_key": settings.firebase_private_key,
        "client_email": settings.firebase_client_email,
        "client_id": settings.firebase_client_id,
        "auth_uri": settings.firebase_auth_uri,
        "token_uri": settings.firebase_token_uri,
        "auth_provider_x509_cert_url": settings.firebase_auth_provider_x509_cert_url,
        "client_x509_cert_url": settings.firebase_client_x509_cert_url,
        "universe_domain": settings.firebase_universe_domain,
    }
