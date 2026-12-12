"""Bearer-token identity: signature, expiry, per-user isolation, and no header fallback when auth is on."""

import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.config import get_settings
from app.core import security
from app.core.database import Base, engine
from app.main import app

pytestmark = pytest.mark.asyncio(loop_scope="module")

KEY = Ed25519PrivateKey.generate()
OTHER_KEY = Ed25519PrivateKey.generate()


class _StubJWKS:
    def get_signing_key_from_jwt(self, _token):
        return type("K", (), {"key": KEY.public_key()})()


def token(sub: str, email: str, *, key=KEY, exp_in: int = 600) -> str:
    now = int(time.time())
    claims = {"sub": sub, "email": email, "name": email.split("@")[0], "iat": now, "exp": now + exp_in}
    return jwt.encode(claims, key, algorithm="EdDSA")


def bearer(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module", autouse=True)
async def schema():
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"test database unavailable: {exc}")
    yield
    await engine.dispose()


@pytest.fixture
def auth_on(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "auth_jwks_url", "https://auth.example/jwks.json")
    monkeypatch.setattr(security, "_jwks_client", lambda _url: _StubJWKS())
    yield


@pytest.fixture(scope="module")
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


async def test_requires_token(client, auth_on):
    r = await client.get("/api/projects")
    assert r.status_code == 401
    # The development header must not grant access once auth is configured.
    r = await client.get("/api/projects", headers={"X-User-Email": "someone@example.org"})
    assert r.status_code == 401


async def test_rejects_bad_signature_and_expired(client, auth_on):
    sub = str(uuid.uuid4())
    assert (await client.get("/api/projects", headers=bearer(token(sub, "x@e.org", key=OTHER_KEY)))).status_code == 401
    assert (await client.get("/api/projects", headers=bearer(token(sub, "x@e.org", exp_in=-120)))).status_code == 401
    assert (await client.get("/api/projects", headers=bearer("not-a-jwt"))).status_code == 401


async def test_valid_tokens_isolate_users(client, auth_on):
    a, b = bearer(token("user-a", "a@e.org")), bearer(token("user-b", "b@e.org"))
    r = await client.post("/api/projects", json={"title": "A's project"}, headers=a)
    assert r.status_code == 201, r.text
    assert [p["title"] for p in (await client.get("/api/projects", headers=a)).json()] == ["A's project"]
    assert (await client.get("/api/projects", headers=b)).json() == []
    # Same sub with a new email is still the same user.
    a2 = bearer(token("user-a", "a-renamed@e.org"))
    assert [p["title"] for p in (await client.get("/api/projects", headers=a2)).json()] == ["A's project"]


async def test_email_owned_by_other_identity_is_refused(client, auth_on):
    await client.get("/api/projects", headers=bearer(token("owner", "shared@e.org")))
    r = await client.get("/api/projects", headers=bearer(token("intruder", "shared@e.org")))
    assert r.status_code == 409


async def test_unverified_email_cannot_adopt_pre_auth_user(client, auth_on, monkeypatch):
    # A row created before auth existed (development header identity).
    s = get_settings()
    monkeypatch.setattr(s, "auth_jwks_url", None)
    await client.post("/api/projects", json={"title": "legacy"}, headers={"X-User-Email": "legacy@e.org"})
    monkeypatch.setattr(s, "auth_jwks_url", "https://auth.example/jwks.json")
    assert (await client.get("/api/projects", headers=bearer(token("new-sub", "legacy@e.org")))).status_code == 409


async def test_production_without_auth_refuses(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "auth_jwks_url", None)
    monkeypatch.setattr(s, "environment", "production")
    assert (await client.get("/api/projects", headers={"X-User-Email": "a@e.org"})).status_code == 503
