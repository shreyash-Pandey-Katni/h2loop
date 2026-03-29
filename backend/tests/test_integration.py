"""Integration tests — TC-INT-01 through TC-INT-05.

Uses real ast_analyzer and ast_mermaid (DIAGRAM_MODE=ast), no LLM mocks needed.
Now uses async SQLite via database module.
"""

import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.models import JobStatus
from app.mermaid_validator import validate
from app import database, context, worker


@pytest_asyncio.fixture(autouse=True)
async def setup_env(monkeypatch):
    monkeypatch.setenv("DIAGRAM_MODE", "ast")
    context.set_loop(asyncio.get_running_loop())
    await database.init_db(":memory:")
    worker.start()
    yield
    await database.close_db()
    context.set_loop(None)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def _poll_until_done(client, job_id, timeout=10):
    """Poll GET /api/jobs/{job_id} until status is completed or failed."""
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = await client.get(f"/api/jobs/{job_id}")
        body = resp.json()
        if body["status"] in (JobStatus.COMPLETED.value, JobStatus.FAILED.value):
            return body
        await asyncio.sleep(0.2)
    raise TimeoutError(f"Job {job_id} did not complete in {timeout}s")


@pytest.mark.asyncio
async def test_full_pipeline_two_functions(client):
    """TC-INT-01"""
    code = "int add(int a, int b) { return a + b; }\nint mul(int a, int b) { return a * b; }"
    resp = await client.post("/api/jobs", json={"code": code})
    assert resp.status_code == 201
    job_id = resp.json()["job_id"]

    body = await _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    assert body["total_functions"] == 2
    assert body["processed_functions"] == 2
    assert len(body["results"]) == 2
    names = [r["name"] for r in body["results"]]
    assert "add" in names
    assert "mul" in names
    for r in body["results"]:
        assert r["mermaid"].startswith("flowchart TD")


@pytest.mark.asyncio
async def test_no_functions_completes_with_zero_results(client):
    """TC-INT-02"""
    resp = await client.post("/api/jobs", json={"code": "struct Foo { int x; };"})
    job_id = resp.json()["job_id"]

    body = await _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    assert body["total_functions"] == 0
    assert body["results"] == []


@pytest.mark.asyncio
async def test_job_appears_in_list(client):
    """TC-INT-03"""
    resp = await client.post("/api/jobs", json={"code": "int f(void){return 0;}"})
    job_id = resp.json()["job_id"]

    resp = await client.get("/api/jobs")
    ids = [j["job_id"] for j in resp.json()]
    assert job_id in ids


@pytest.mark.asyncio
async def test_ast_output_passes_validator(client):
    """TC-INT-04"""
    code = "int square(int x) { return x * x; }"
    resp = await client.post("/api/jobs", json={"code": code})
    job_id = resp.json()["job_id"]

    body = await _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    for r in body["results"]:
        ok, msg = validate(r["mermaid"])
        assert ok, f"Validation failed for {r['name']}: {msg}"


@pytest.mark.asyncio
async def test_concurrent_submissions(client):
    """TC-INT-05"""
    results = []

    async def submit(i):
        resp = await client.post("/api/jobs", json={"code": f"int f{i}(void){{ return {i}; }}"})
        jid = resp.json()["job_id"]
        body = await _poll_until_done(client, jid, timeout=30)
        results.append(body["status"])

    await asyncio.gather(*[submit(i) for i in range(5)])

    assert len(results) == 5
    for status in results:
        assert status in (JobStatus.COMPLETED.value, JobStatus.FAILED.value)
