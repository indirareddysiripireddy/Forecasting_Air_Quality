import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select

from app.core.errors import APIError
from app.database.session import get_session
from app.models import AuthSession, User

password_hasher = PasswordHash.recommended()
dummy_hash = password_hasher.hash(secrets.token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def issue_session(session, user, settings, family_id=None):
    now = datetime.now(UTC)
    refresh = secrets.token_urlsafe(48)
    auth_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=token_hash(refresh),
        family_id=family_id or uuid.uuid4(),
        expires_at=now + timedelta(days=settings.refresh_token_days),
    )
    session.add(auth_session)
    session.flush()
    claims = {
        "sub": str(user.id),
        "sid": str(auth_session.id),
        "jti": str(uuid.uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    access = jwt.encode(claims, settings.jwt_signing_secret.get_secret_value(), algorithm="HS256")
    return {
        "access_token": access,
        "token_type": "Bearer",
        "expires_in": settings.access_token_minutes * 60,
    }, refresh


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session=Depends(get_session),
):
    unauthorized = APIError(401, "UNAUTHORIZED", "A valid access token is required")
    if not credentials:
        raise unauthorized
    settings = request.app.state.settings
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_signing_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "sid", "exp", "iat", "jti", "iss", "aud"]},
        )
        user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise unauthorized from None
    auth_session = session.get(AuthSession, session_id)
    user = session.get(User, user_id)
    if (
        not user
        or not user.active
        or not auth_session
        or auth_session.user_id != user.id
        or auth_session.revoked_at
        or auth_session.expires_at <= datetime.now(UTC)
    ):
        raise unauthorized
    return user


def csrf_check(request: Request):
    origin = request.headers.get("origin")
    trusted = request.app.state.settings.allowed_origins + [str(request.base_url).rstrip("/")]
    if request.headers.get("x-csrf-protection") != "1" or (origin and origin not in trusted):
        raise APIError(403, "CSRF_REJECTED", "Trusted origin and CSRF header are required")


def require_admin(user=Depends(current_user)):
    if user.role != "admin":
        raise APIError(403, "FORBIDDEN", "Administrator access is required")
    return user


def locked_refresh(session, token):
    if not token:
        raise APIError(401, "UNAUTHORIZED", "Refresh session is required")
    row = session.scalar(
        select(AuthSession)
        .where(AuthSession.refresh_token_hash == token_hash(token))
        .with_for_update()
    )
    if not row or row.expires_at <= datetime.now(UTC):
        raise APIError(401, "UNAUTHORIZED", "Refresh session is invalid")
    if row.revoked_at:
        # Persist family revocation even though the HTTP request fails.
        for related in session.scalars(
            select(AuthSession).where(AuthSession.family_id == row.family_id)
        ):
            related.revoked_at = datetime.now(UTC)
        session.commit()
        raise APIError(401, "SESSION_REUSE", "Refresh session has been revoked")
    return row
