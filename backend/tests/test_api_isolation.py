"""Projects, collections and notes must be invisible across users."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.database import Base, engine
from app.main import app
from app.models.paper import Paper, PaperSource

pytestmark = pytest.mark.asyncio(loop_scope="module")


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


@pytest.fixture(scope="module")
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


async def _paper_id() -> str:
    from app.core.database import SessionLocal

    async with SessionLocal() as s:
        p = Paper(title="A test paper title", normalized_title="a test paper title", fields_of_study=[], concepts=[])
        s.add(p)
        await s.flush()
        s.add(PaperSource(paper_id=p.id, source="arxiv", external_id=f"test-{p.id}"))
        await s.commit()
        return str(p.id)


async def test_user_isolation(client):
    alice = {"X-User-Email": "alice@example.org"}
    bob = {"X-User-Email": "bob@example.org"}
    r = await client.post("/api/projects", json={"title": "Alice project", "research_question": "Q?"}, headers=alice)
    assert r.status_code == 201
    pid = r.json()["id"]
    cols = (await client.get("/api/collections", headers=alice)).json()
    assert len(cols) == 1 and cols[0]["project_id"] == pid  # default reading list

    assert (await client.get(f"/api/projects/{pid}", headers=bob)).status_code == 404
    assert (await client.get("/api/projects", headers=bob)).json() == []
    assert (await client.get(f"/api/collections/{cols[0]['id']}", headers=bob)).status_code == 404

    paper_id = await _paper_id()
    r = await client.post(f"/api/collections/{cols[0]['id']}/papers", json={"paper_id": paper_id}, headers=bob)
    assert r.status_code == 404
    r = await client.post(f"/api/collections/{cols[0]['id']}/papers", json={"paper_id": paper_id}, headers=alice)
    assert r.status_code == 201
    r = await client.patch(f"/api/collections/{cols[0]['id']}/papers/{paper_id}", json={"status": "reading", "tags": ["a", "a", " b "]}, headers=alice)
    assert r.json() == {"status": "reading", "tags": ["a", "b"]}

    note = (await client.post("/api/notes", json={"content": "private", "paper_id": paper_id}, headers=alice)).json()
    assert (await client.delete(f"/api/notes/{note['id']}", headers=bob)).status_code == 404
    detail_bob = (await client.get(f"/api/papers/{paper_id}", headers=bob)).json()
    assert detail_bob["notes"] == [] and detail_bob["collections"] == []
    detail_alice = (await client.get(f"/api/papers/{paper_id}", headers=alice)).json()
    assert len(detail_alice["notes"]) == 1 and detail_alice["collections"][0]["status"] == "reading"

    r = await client.post("/api/papers/export/bibtex", json={"collection_id": cols[0]["id"]}, headers=bob)
    assert r.status_code == 404
    r = await client.post("/api/papers/export/bibtex", json={"collection_id": cols[0]["id"]}, headers=alice)
    assert r.status_code == 200 and "A test paper title" in r.text
