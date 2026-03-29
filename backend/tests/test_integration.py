"""Integration tests — TC-INT-01 through TC-INT-05.

Uses real ast_analyzer and ast_mermaid (DIAGRAM_MODE=ast), no LLM mocks needed.
"""

import os
import time
import threading
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.models import job_store, JobStatus
from app.mermaid_validator import validate


@pytest.fixture(autouse=True)
def clear_jobs():
    job_store._jobs.clear()
    yield
    job_store._jobs.clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _poll_until_done(client, job_id, timeout=10):
    """Poll GET /api/jobs/{job_id} until status is completed or failed."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/jobs/{job_id}")
        body = resp.json()
        if body["status"] in (JobStatus.COMPLETED.value, JobStatus.FAILED.value):
            return body
        time.sleep(0.2)
    raise TimeoutError(f"Job {job_id} did not complete in {timeout}s")


@patch.dict(os.environ, {"DIAGRAM_MODE": "ast"})
def test_full_pipeline_two_functions(client):
    """TC-INT-01"""
    code = "int add(int a, int b) { return a + b; }\nint mul(int a, int b) { return a * b; }"
    resp = client.post("/api/jobs", json={"code": code})
    assert resp.status_code == 201
    job_id = resp.json()["job_id"]

    body = _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    assert body["total_functions"] == 2
    assert body["processed_functions"] == 2
    assert len(body["results"]) == 2
    names = [r["name"] for r in body["results"]]
    assert "add" in names
    assert "mul" in names
    for r in body["results"]:
        assert r["mermaid"].startswith("flowchart TD")


@patch.dict(os.environ, {"DIAGRAM_MODE": "ast"})
def test_no_functions_completes_with_zero_results(client):
    """TC-INT-02"""
    resp = client.post("/api/jobs", json={"code": "struct Foo { int x; };"})
    job_id = resp.json()["job_id"]

    body = _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    assert body["total_functions"] == 0
    assert body["results"] == []


@patch.dict(os.environ, {"DIAGRAM_MODE": "ast"})
def test_job_appears_in_list(client):
    """TC-INT-03"""
    resp = client.post("/api/jobs", json={"code": "int f(void){return 0;}"})
    job_id = resp.json()["job_id"]

    resp = client.get("/api/jobs")
    ids = [j["job_id"] for j in resp.json()]
    assert job_id in ids


@patch.dict(os.environ, {"DIAGRAM_MODE": "ast"})
def test_ast_output_passes_validator(client):
    """TC-INT-04"""
    code = "int square(int x) { return x * x; }"
    resp = client.post("/api/jobs", json={"code": code})
    job_id = resp.json()["job_id"]

    body = _poll_until_done(client, job_id)
    assert body["status"] == JobStatus.COMPLETED.value
    for r in body["results"]:
        ok, msg = validate(r["mermaid"])
        assert ok, f"Validation failed for {r['name']}: {msg}"


@patch.dict(os.environ, {"DIAGRAM_MODE": "ast"})
def test_concurrent_submissions(client):
    """TC-INT-05"""
    results = []
    lock = threading.Lock()

    def submit(i):
        resp = client.post("/api/jobs", json={"code": f"int f{i}(void){{ return {i}; }}"})
        jid = resp.json()["job_id"]
        body = _poll_until_done(client, jid, timeout=30)
        with lock:
            results.append(body["status"])

    threads = [threading.Thread(target=submit, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(results) == 5
    for status in results:
        assert status in (JobStatus.COMPLETED.value, JobStatus.FAILED.value)
