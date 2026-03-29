"""Tests for models.py — TC-JS-01 through TC-JS-05.

With SQLite persistence, JobStore is removed. These tests verify the
dataclass defaults and the database layer's create/get behavior.
"""

import pytest
import pytest_asyncio
from app.models import JobStatus, FunctionResult
from app import database


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    await database.init_db(":memory:")
    yield
    await database.close_db()


@pytest.mark.asyncio
async def test_create_job_defaults():
    """TC-JS-01"""
    job = await database.create_job("int main(){}")
    assert job.status == JobStatus.PENDING
    assert job.total_functions == 0
    assert job.processed_functions == 0
    assert job.results == []
    assert job.error_message is None
    assert job.code == "int main(){}"
    assert isinstance(job.job_id, str) and len(job.job_id) > 0


@pytest.mark.asyncio
async def test_unique_job_ids():
    """TC-JS-02"""
    job1 = await database.create_job("a")
    job2 = await database.create_job("b")
    assert job1.job_id != job2.job_id


@pytest.mark.asyncio
async def test_get_job_returns_created_job():
    """TC-JS-03"""
    job = await database.create_job("code")
    retrieved = await database.get_job(job.job_id)
    assert retrieved is not None
    assert retrieved.job_id == job.job_id


@pytest.mark.asyncio
async def test_get_job_unknown_returns_none():
    """TC-JS-04"""
    assert await database.get_job("nonexistent") is None


@pytest.mark.asyncio
async def test_results_accept_function_result():
    """TC-JS-05"""
    job = await database.create_job("code")
    await database.add_function_result(job.job_id, 0, "f", "int f(){}", "flowchart TD")
    updated = await database.get_job(job.job_id)
    assert len(updated.results) == 1
    assert updated.results[0].name == "f"
