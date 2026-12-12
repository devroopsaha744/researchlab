"""Request identity.

Production: users sign in through Neon Auth (managed Better Auth) in the web app, which sends a short-lived
EdDSA-signed JWT as `Authorization: Bearer <token>`. We verify it against the branch's JWKS and map its `sub`
to a row in `users` (created on first sign-in). Every repository filters by `user_id`, so this dependency is
the single place identity is decided.

Development: when `AUTH_JWKS_URL` is unset and `ENVIRONMENT` is not production, the `X-User-Email` header
(default `researcher@local`) selects the user, so local runs and tests need no identity provider.
"""

import asyncio
from functools import lru_cache

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.database import get_session
from app.core.logging import get_logger
from app.models.user import User

log = get_logger(__name__)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Sign in required",
    headers={"WWW-Authenticate": "Bearer"},
)


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    # Caches keys in-process; unknown `kid`s trigger a refetch, so key rotation is handled.
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=10)


def decode_token(token: str) -> dict:
    """Verify signature, expiry and (when configured) issuer. Raises jwt.PyJWTError on any failure."""
    s = get_settings()
    signing_key = _jwks_client(s.auth_jwks_url).get_signing_key_from_jwt(token)
    options = {"require": ["exp", "sub"], "verify_aud": False}
    kwargs = {"issuer": s.auth_issuer} if s.auth_issuer else {}
    return jwt.decode(token, signing_key.key, algorithms=["EdDSA"], options=options, leeway=30, **kwargs)


async def _user_from_claims(session: AsyncSession, claims: dict) -> User:
    sub = str(claims["sub"])
    email = (claims.get("email") or f"{sub}@users.researchlab").strip().lower()
    name = claims.get("name") or email.split("@")[0]

    user = (await session.execute(select(User).where(User.auth_subject == sub))).scalar_one_or_none()
    if user is not None:
        return user
    # First sign-in: adopt a pre-auth row with the same email only when the provider verified that email;
    # otherwise anyone could sign up with someone else's address and take over their data.
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is not None and user.auth_subject is None and claims.get("email_verified") is True:
        user.auth_subject = sub
    elif user is None:
        user = User(email=email, display_name=name, auth_subject=sub)
        session.add(user)
    else:
        # Email already belongs to a different identity: refuse rather than merge two people's data.
        log.warning("email already linked to another identity", extra={"sub": sub})
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This email is linked to another account")
    try:
        await session.commit()
    except IntegrityError:
        # Two first requests raced; the other one created the row.
        await session.rollback()
        user = (await session.execute(select(User).where(User.auth_subject == sub))).scalar_one()
    await session.refresh(user)
    return user


async def _dev_user(session: AsyncSession, header_email: str | None) -> User:
    email = (header_email or get_settings().default_user_email).strip().lower()
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        user = User(email=email, display_name=email.split("@")[0])
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user


async def current_user(
    session: AsyncSession = Depends(get_session),
    authorization: str | None = Header(default=None),
    x_user_email: str | None = Header(default=None),
) -> User:
    s = get_settings()
    if s.auth_jwks_url:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise _UNAUTHORIZED
        token = authorization.split(" ", 1)[1].strip()
        try:
            # PyJWKClient fetches keys with blocking I/O; keep it off the event loop.
            claims = await asyncio.to_thread(decode_token, token)
        except jwt.PyJWTError as exc:
            log.info("rejected token", extra={"error": type(exc).__name__})
            raise _UNAUTHORIZED from None
        return await _user_from_claims(session, claims)

    if s.environment == "production":
        # Never fall back to header identity in production: that would let anyone pick any user.
        log.error("AUTH_JWKS_URL is not set in production; refusing user-scoped requests")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication is not configured")
    return await _dev_user(session, x_user_email)
