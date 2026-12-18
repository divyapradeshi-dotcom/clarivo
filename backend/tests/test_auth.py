from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from clerk_backend_api.security.types import AuthStatus
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

import app.auth as auth_module
from app.auth import (
    ClerkUser,
    clerk_user_uuid,
    get_current_user,
)
from app.config import get_settings
from app.main import app


def _bearer(token: str = "fake-session-token") -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_missing_bearer_token_returns_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=None)

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_get_current_user_verifies_token_and_reads_role(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "CLERK_SECRET_KEY", "sk_test_dummy", raising=False)
    monkeypatch.setattr(settings, "CLERK_JWT_KEY", None, raising=False)
    monkeypatch.setattr(
        settings,
        "CLERK_AUTHORIZED_PARTIES",
        ["http://localhost:5173"],
        raising=False,
    )

    captured: dict[str, object] = {}

    def _fake_authenticate(request: object, options: object) -> SimpleNamespace:
        captured["request"] = request
        captured["options"] = options
        return SimpleNamespace(
            status=AuthStatus.SIGNED_IN,
            payload={
                "sub": "user_verified_123",
                "sid": "sess_abc",
                "metadata": {"role": "Analyst"},
            },
        )

    monkeypatch.setattr(auth_module, "authenticate_request", _fake_authenticate)

    user = get_current_user(credentials=_bearer("verified-token"))

    assert isinstance(user, ClerkUser)
    assert user.clerk_user_id == "user_verified_123"
    assert user.user_id == clerk_user_uuid("user_verified_123")
    assert user.user_id == uuid.uuid5(auth_module.CLERK_USER_UUID_NAMESPACE, "user_verified_123")
    assert user.role == "Analyst"
    assert user.session_id == "sess_abc"

    request = captured["request"]
    options = captured["options"]
    assert request.headers["Authorization"] == "Bearer verified-token"
    assert options.secret_key == "sk_test_dummy"
    assert options.jwt_key is None
    assert options.authorized_parties == ["http://localhost:5173"]
    assert options.accepts_token == ["session_token"]


def test_get_current_user_defaults_role_to_member(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "CLERK_SECRET_KEY", "sk_test_dummy", raising=False)
    monkeypatch.setattr(
        auth_module,
        "authenticate_request",
        lambda _request, _options: SimpleNamespace(
            status=AuthStatus.SIGNED_IN,
            payload={"sub": "user_plain"},
        ),
    )

    user = get_current_user(credentials=_bearer())

    assert user.role == "member"
    assert user.user_id == clerk_user_uuid("user_plain")


def test_get_current_user_rejects_signed_out_state(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "CLERK_SECRET_KEY", "sk_test_dummy", raising=False)
    monkeypatch.setattr(
        auth_module,
        "authenticate_request",
        lambda _request, _options: SimpleNamespace(
            status=AuthStatus.SIGNED_OUT,
            reason=SimpleNamespace(value="token-invalid"),
            payload=None,
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=_bearer("invalid-token"))

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_get_current_user_requires_backend_clerk_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "CLERK_SECRET_KEY", None, raising=False)
    monkeypatch.setattr(settings, "CLERK_JWT_KEY", None, raising=False)

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=_bearer())

    assert exc_info.value.status_code == 503


def test_every_api_route_requires_clerk_authentication() -> None:
    openapi_paths = app.openapi()["paths"]
    api_paths = sorted(path for path in openapi_paths if path.startswith("/api"))
    assert api_paths

    with TestClient(app) as client:
        for path in api_paths:
            methods = openapi_paths[path]
            method = "post" if "post" in methods else "get"
            url = path.replace("{conversation_id}", str(uuid.uuid4()))
            response = client.request(
                method.upper(),
                url,
                json={} if method == "post" else None,
                headers={
                    "X-User-Id": str(uuid.uuid4()),
                    "X-User-Role": "Admin",
                },
            )
            assert response.status_code == 401, (method, path, response.text)
            assert response.headers.get("WWW-Authenticate") == "Bearer"


def test_health_endpoint_is_public() -> None:
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code != 401


def test_cors_allows_only_frontend_origin_and_authorization_header() -> None:
    origin = get_settings().FRONTEND_ORIGIN
    with TestClient(app) as client:
        allowed = client.options(
            "/api/ask",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == origin
        allowed_headers = allowed.headers.get("access-control-allow-headers", "").lower()
        assert "authorization" in allowed_headers
        assert "x-user-id" not in allowed_headers
        assert "x-user-role" not in allowed_headers

        rejected = client.options(
            "/api/ask",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert rejected.headers.get("access-control-allow-origin") is None
