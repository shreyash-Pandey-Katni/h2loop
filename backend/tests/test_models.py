"""Tests for models.py — TC-JS-01 through TC-JS-06."""

import threading
from app.models import JobStore, JobStatus, FunctionResult


def _fresh_store() -> JobStore:
    return JobStore()


def test_create_job_defaults():
    """TC-JS-01"""
    store = _fresh_store()
    job = store.create_job("int main(){}")
    assert job.status == JobStatus.PENDING
    assert job.total_functions == 0
    assert job.processed_functions == 0
    assert job.results == []
    assert job.error_message is None
    assert job.code == "int main(){}"
    assert isinstance(job.job_id, str) and len(job.job_id) > 0


def test_unique_job_ids():
    """TC-JS-02"""
    store = _fresh_store()
    job1 = store.create_job("a")
    job2 = store.create_job("b")
    assert job1.job_id != job2.job_id


def test_get_job_returns_created_job():
    """TC-JS-03"""
    store = _fresh_store()
    job = store.create_job("code")
    retrieved = store.get_job(job.job_id)
    assert retrieved is job


def test_get_job_unknown_returns_none():
    """TC-JS-04"""
    store = _fresh_store()
    assert store.get_job("nonexistent") is None


def test_results_accept_function_result():
    """TC-JS-05"""
    store = _fresh_store()
    job = store.create_job("code")
    fr = FunctionResult(name="f", code="int f(){}", mermaid="flowchart TD")
    job.results.append(fr)
    assert len(job.results) == 1
    assert job.results[0].name == "f"


def test_concurrent_creates_unique_ids():
    """TC-JS-06"""
    store = _fresh_store()
    ids = []
    lock = threading.Lock()

    def create():
        job = store.create_job("code")
        with lock:
            ids.append(job.job_id)

    threads = [threading.Thread(target=create) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(ids) == 50
    assert len(set(ids)) == 50
