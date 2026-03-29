"""Tests for REST API endpoints — TC-API-01 through TC-API-11."""

import pytest
import pytest_asyncio
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.models import JobStatus
from app import database


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    await database.init_db(":memory:")
    yield
    await database.close_db()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---- POST /api/jobs --------------------------------------------------

@pytest.mark.asyncio
async def test_create_job_returns_201(client):
    """TC-API-01"""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(void){return 0;}"})
    assert resp.status_code == 201
    body = resp.json()
    assert "job_id" in body
    assert len(body["job_id"]) > 0
    assert body["status"] == JobStatus.PENDING.value


@pytest.mark.asyncio
async def test_create_job_missing_code_422(client):
    """TC-API-02"""
    resp = await client.post("/api/jobs", json={})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_job_enqueues(client):
    """TC-API-03"""
    with patch("app.worker.enqueue") as mock_enqueue:
        resp = await client.post("/api/jobs", json={"code": "int f(){}"})
    job_id = resp.json()["job_id"]
    mock_enqueue.assert_called_once_with(job_id)


# ---- GET /api/jobs ---------------------------------------------------

@pytest.mark.asyncio
async def test_list_jobs_empty(client):
    """TC-API-04"""
    resp = await client.get("/api/jobs")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_jobs_returns_all(client):
    """TC-API-05"""
    with patch("app.worker.enqueue"):
        for i in range(3):
            await client.post("/api/jobs", json={"code": f"int f{i}(){{}}"})
    resp = await client.get("/api/jobs")
    assert len(resp.json()) == 3


@pytest.mark.asyncio
async def test_list_jobs_no_code_field(client):
    """TC-API-06"""
    with patch("app.worker.enqueue"):
        await client.post("/api/jobs", json={"code": "int f(){}"})
    resp = await client.get("/api/jobs")
    for job in resp.json():
        assert "code" not in job


@pytest.mark.asyncio
async def test_list_jobs_required_fields(client):
    """TC-API-07"""
    with patch("app.worker.enqueue"):
        await client.post("/api/jobs", json={"code": "int f(){}"})
    resp = await client.get("/api/jobs")
    required = {"job_id", "status", "total_functions", "processed_functions", "results", "error"}
    for job in resp.json():
        assert required.issubset(set(job.keys()))


# ---- GET /api/jobs/{job_id} -----------------------------------------

@pytest.mark.asyncio
async def test_get_job_existing(client):
    """TC-API-08"""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(){return 1;}"})
    job_id = resp.json()["job_id"]

    resp = await client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == "int f(){return 1;}"


@pytest.mark.asyncio
async def test_get_job_not_found(client):
    """TC-API-09"""
    resp = await client.get("/api/jobs/does-not-exist")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_job_completed_results(client):
    """TC-API-10"""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(){return 0;}"})
    job_id = resp.json()["job_id"]

    await database.update_job_status(job_id, JobStatus.COMPLETED)
    await database.update_job_counts(job_id, total_functions=1, processed_functions=1)
    await database.add_function_result(job_id, 0, "f", "int f(){return 0;}", "flowchart TD\n    N1 --> N2")

    resp = await client.get(f"/api/jobs/{job_id}")
    body = resp.json()
    assert len(body["results"]) == 1
    assert body["results"][0]["name"] == "f"
    assert body["results"][0]["mermaid"].startswith("flowchart TD")


@pytest.mark.asyncio
async def test_get_job_results_mermaid_starts_with_flowchart(client):
    """TC-API-11"""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int g(){}"})
    job_id = resp.json()["job_id"]

    await database.update_job_status(job_id, JobStatus.COMPLETED)
    await database.add_function_result(job_id, 0, "g", "int g(){}", "flowchart TD\n    N1 --> N2")

    resp = await client.get(f"/api/jobs/{job_id}")
    for r in resp.json()["results"]:
        assert r["mermaid"].startswith("flowchart TD")


# ---- diagram_mode tests ---------------------------------------------

@pytest.mark.asyncio
async def test_create_job_with_diagram_mode(client):
    """TC-API-12: POST /api/jobs with diagram_mode='ast' returns 201."""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(){}", "diagram_mode": "ast"})
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_create_job_invalid_diagram_mode_422(client):
    """TC-API-13: POST /api/jobs with invalid diagram_mode returns 422."""
    resp = await client.post("/api/jobs", json={"code": "int f(){}", "diagram_mode": "invalid"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_get_job_includes_diagram_mode(client):
    """TC-API-14: GET /api/jobs/{id} includes diagram_mode in response."""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(){}", "diagram_mode": "ast"})
    job_id = resp.json()["job_id"]

    resp = await client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["diagram_mode"] == "ast"


@pytest.mark.asyncio
async def test_get_job_diagram_mode_null_when_omitted(client):
    """TC-API-15: GET /api/jobs/{id} returns diagram_mode=null when not specified."""
    with patch("app.worker.enqueue"):
        resp = await client.post("/api/jobs", json={"code": "int f(){}"})
    job_id = resp.json()["job_id"]

    resp = await client.get(f"/api/jobs/{job_id}")
    assert resp.json()["diagram_mode"] is None
