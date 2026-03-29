"""Tests for REST API endpoints — TC-API-01 through TC-API-11."""

import time
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.models import job_store, JobStatus, FunctionResult


@pytest.fixture(autouse=True)
def clear_jobs():
    """Reset job store between tests."""
    job_store._jobs.clear()
    yield
    job_store._jobs.clear()


@pytest.fixture
def client():
    return TestClient(app)


# ---- POST /api/jobs --------------------------------------------------

def test_create_job_returns_201(client):
    """TC-API-01"""
    with patch("app.worker.enqueue"):
        resp = client.post("/api/jobs", json={"code": "int f(void){return 0;}"})
    assert resp.status_code == 201
    body = resp.json()
    assert "job_id" in body
    assert len(body["job_id"]) > 0
    assert body["status"] == JobStatus.PENDING.value


def test_create_job_missing_code_422(client):
    """TC-API-02"""
    resp = client.post("/api/jobs", json={})
    assert resp.status_code == 422


def test_create_job_enqueues(client):
    """TC-API-03"""
    with patch("app.worker.enqueue") as mock_enqueue:
        resp = client.post("/api/jobs", json={"code": "int f(){}"})
    job_id = resp.json()["job_id"]
    mock_enqueue.assert_called_once_with(job_id)


# ---- GET /api/jobs ---------------------------------------------------

def test_list_jobs_empty(client):
    """TC-API-04"""
    resp = client.get("/api/jobs")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_jobs_returns_all(client):
    """TC-API-05"""
    with patch("app.worker.enqueue"):
        for i in range(3):
            client.post("/api/jobs", json={"code": f"int f{i}(){{}}"})
    resp = client.get("/api/jobs")
    assert len(resp.json()) == 3


def test_list_jobs_no_code_field(client):
    """TC-API-06"""
    with patch("app.worker.enqueue"):
        client.post("/api/jobs", json={"code": "int f(){}"})
    resp = client.get("/api/jobs")
    for job in resp.json():
        assert "code" not in job


def test_list_jobs_required_fields(client):
    """TC-API-07"""
    with patch("app.worker.enqueue"):
        client.post("/api/jobs", json={"code": "int f(){}"})
    resp = client.get("/api/jobs")
    required = {"job_id", "status", "total_functions", "processed_functions", "results", "error"}
    for job in resp.json():
        assert required.issubset(set(job.keys()))


# ---- GET /api/jobs/{job_id} -----------------------------------------

def test_get_job_existing(client):
    """TC-API-08"""
    with patch("app.worker.enqueue"):
        resp = client.post("/api/jobs", json={"code": "int f(){return 1;}"})
    job_id = resp.json()["job_id"]

    resp = client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == "int f(){return 1;}"


def test_get_job_not_found(client):
    """TC-API-09"""
    resp = client.get("/api/jobs/does-not-exist")
    assert resp.status_code == 404


def test_get_job_completed_results(client):
    """TC-API-10"""
    with patch("app.worker.enqueue"):
        resp = client.post("/api/jobs", json={"code": "int f(){return 0;}"})
    job_id = resp.json()["job_id"]

    # Manually set job as completed with results
    job = job_store.get_job(job_id)
    job.status = JobStatus.COMPLETED
    job.total_functions = 1
    job.processed_functions = 1
    job.results = [FunctionResult(name="f", code="int f(){return 0;}", mermaid="flowchart TD\n    N1 --> N2")]

    resp = client.get(f"/api/jobs/{job_id}")
    body = resp.json()
    assert len(body["results"]) == 1
    assert body["results"][0]["name"] == "f"
    assert body["results"][0]["mermaid"].startswith("flowchart TD")


def test_get_job_results_mermaid_starts_with_flowchart(client):
    """TC-API-11"""
    with patch("app.worker.enqueue"):
        resp = client.post("/api/jobs", json={"code": "int g(){}"})
    job_id = resp.json()["job_id"]

    job = job_store.get_job(job_id)
    job.status = JobStatus.COMPLETED
    job.results = [
        FunctionResult(name="g", code="int g(){}", mermaid="flowchart TD\n    N1 --> N2"),
    ]

    resp = client.get(f"/api/jobs/{job_id}")
    for r in resp.json()["results"]:
        assert r["mermaid"].startswith("flowchart TD")
