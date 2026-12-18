from __future__ import annotations

import logging
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from clerk_backend_api.security import authenticate_request
from clerk_backend_api.security.types import AuthStatus, AuthenticateRequestOptions
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

logger = logging.getLogger(__name__)

# Stable namespace used to map Clerk's opaque string user ids to UUID columns.
CLERK_USER_UUID_NAMESPACE = uuid.UUID("9b2d7a9e-6d6f-4f1a-9a4e-2f8b5c1d7e3a")

_bearer_scheme = HTTPBearer(auto_error=False, scheme_name="ClerkSessionToken")
_UNAVAILABLE_REASONS = frozenset({"server-error", "jwk-failed-to-load"})


@dataclass(frozen=True)
class ClerkUser:
    """Verified Clerk caller identity derived exclusively from the session token."""

    user_id: uuid.UUID
    clerk_user_id: str
    role: str = "member"
    session_id: str | None = None


class _BearerRequest:
    """Minimal request view exposing only the bearer token to Clerk verification."""

    def __init__(self, token: str) -> None:
        self.headers = {"Authorization": f"Bearer {token}"}


def clerk_user_uuid(clerk_user_id: str) -> uuid.UUID:
    """Return a deterministic UUID for a Clerk user id."""
    return uuid.uuid5(CLERK_USER_UUID_NAMESPACE, clerk_user_id)


def _unauthorized(detail: str = "Authentication required.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _extract_role(payload: Mapping[str, Any]) -> str:
    """Read the user's role from supported Clerk token metadata claims."""
    candidates: list[Any] = [payload.get("role")]
    for key in ("metadata", "public_metadata", "publicMetadata"):
        nested = payload.get(key)
        if isinstance(nested, Mapping):
            candidates.append(nested.get("role"))
    for value in candidates:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return "member"


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> ClerkUser:
    """Verify the Clerk session token on every /api request and return the caller identity."""
    if credentials is None or not credentials.credentials.strip():
        raise _unauthorized("Authentication required. Provide a valid Clerk session token.")

    token = credentials.credentials.strip()
    settings = get_settings()
    secret_key = (settings.CLERK_SECRET_KEY or "").strip() or None
    jwt_key = (settings.CLERK_JWT_KEY or "").strip() or None
    if secret_key is None and jwt_key is None:
        logger.error("Clerk authentication is not configured on the backend.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on the server.",
        )

    options = AuthenticateRequestOptions(
        secret_key=secret_key,
        jwt_key=jwt_key,
        authorized_parties=settings.clerk_authorized_parties,
        accepts_token=["session_token"],
    )
    try:
        state = authenticate_request(_BearerRequest(token), options)
    except Exception:
        logger.exception("Clerk token verification failed unexpectedly.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        ) from None

    if state.status != AuthStatus.SIGNED_IN or not isinstance(state.payload, dict):
        reason_value = str(getattr(state.reason, "value", state.reason) or "")
        logger.info("clerk.auth_rejected reason=%s", reason_value)
        if reason_value in _UNAVAILABLE_REASONS:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is temporarily unavailable.",
            )
        raise _unauthorized("Your session is invalid or has expired. Please sign in again.")

    payload: Mapping[str, Any] = state.payload
    raw_user_id = payload.get("sub")
    if not isinstance(raw_user_id, str) or not raw_user_id.strip():
        raise _unauthorized("Your session is missing a user identifier. Please sign in again.")
    clerk_user_id = raw_user_id.strip()
    session_id = payload.get("sid")
    return ClerkUser(
        user_id=clerk_user_uuid(clerk_user_id),
        clerk_user_id=clerk_user_id,
        role=_extract_role(payload),
        session_id=session_id.strip() if isinstance(session_id, str) and session_id.strip() else None,
    )
