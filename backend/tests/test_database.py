"""Tests for database.py — async SQLite persistence layer."""

import pytest
import pytest_asyncio
from app import database
from app.models import JobStatus


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Use in-memory SQLite for each test."""
    await database.init_db(":memory:")
    yield
    await database.close_db()


@pytest.mark.asyncio
async def test_create_job_defaults():
    job = await database.create_job("int main(){}")
    assert job.status == JobStatus.PENDING
    assert job.total_functions == 0
    assert job.processed_functions == 0
    assert job.results == []
    assert job.error_message is None
    assert job.code == "int main(){}"
    assert isinstance(job.job_id, str) and len(job.job_id) > 0


@pytest.mark.asyncio
async def test_create_job_with_model():
    job = await database.create_job("int f(){}", model="ollama/granite4")
    assert job.model == "ollama/granite4"


@pytest.mark.asyncio
async def test_unique_job_ids():
    j1 = await database.create_job("a")
    j2 = await database.create_job("b")
    assert j1.job_id != j2.job_id


@pytest.mark.asyncio
async def test_get_job_returns_created():
    job = await database.create_job("code")
    retrieved = await database.get_job(job.job_id)
    assert retrieved is not None
    assert retrieved.job_id == job.job_id
    assert retrieved.code == "code"


@pytest.mark.asyncio
async def test_get_job_unknown_returns_none():
    assert await database.get_job("nonexistent") is None


@pytest.mark.asyncio
async def test_all_jobs_empty():
    jobs = await database.all_jobs()
    assert jobs == []


@pytest.mark.asyncio
async def test_all_jobs_returns_all():
    for i in range(3):
        await database.create_job(f"code{i}")
    jobs = await database.all_jobs()
    assert len(jobs) == 3


@pytest.mark.asyncio
async def test_update_job_status():
    job = await database.create_job("code")
    await database.update_job_status(job.job_id, JobStatus.RUNNING)
    updated = await database.get_job(job.job_id)
    assert updated.status == JobStatus.RUNNING


@pytest.mark.asyncio
async def test_update_job_status_with_error():
    job = await database.create_job("code")
    await database.update_job_status(job.job_id, JobStatus.FAILED, error_message="boom")
    updated = await database.get_job(job.job_id)
    assert updated.status == JobStatus.FAILED
    assert updated.error_message == "boom"


@pytest.mark.asyncio
async def test_update_job_counts():
    job = await database.create_job("code")
    await database.update_job_counts(job.job_id, total_functions=5)
    updated = await database.get_job(job.job_id)
    assert updated.total_functions == 5
    assert updated.processed_functions == 0

    await database.update_job_counts(job.job_id, processed_functions=3)
    updated = await database.get_job(job.job_id)
    assert updated.processed_functions == 3


@pytest.mark.asyncio
async def test_add_function_result():
    job = await database.create_job("code")
    await database.add_function_result(job.job_id, 0, "f", "int f(){}", "flowchart TD")
    updated = await database.get_job(job.job_id)
    assert len(updated.results) == 1
    assert updated.results[0].name == "f"
    assert updated.results[0].code == "int f(){}"
    assert updated.results[0].mermaid == "flowchart TD"


@pytest.mark.asyncio
async def test_add_multiple_function_results_ordered():
    job = await database.create_job("code")
    await database.add_function_result(job.job_id, 0, "a", "void a(){}", "flowchart TD\n    A")
    await database.add_function_result(job.job_id, 1, "b", "void b(){}", "flowchart TD\n    B")
    updated = await database.get_job(job.job_id)
    assert len(updated.results) == 2
    assert updated.results[0].name == "a"
    assert updated.results[1].name == "b"


@pytest.mark.asyncio
async def test_update_function_mermaid():
    job = await database.create_job("code")
    await database.add_function_result(job.job_id, 0, "f", "int f(){}", "old")
    await database.update_function_mermaid(job.job_id, 0, "new flowchart")
    updated = await database.get_job(job.job_id)
    assert updated.results[0].mermaid == "new flowchart"


@pytest.mark.asyncio
async def test_all_jobs_includes_function_results():
    job = await database.create_job("code")
    await database.add_function_result(job.job_id, 0, "f", "int f(){}", "flowchart TD")
    jobs = await database.all_jobs()
    assert len(jobs) == 1
    assert len(jobs[0].results) == 1


@pytest.mark.asyncio
async def test_create_job_with_diagram_mode():
    job = await database.create_job("int f(){}", diagram_mode="ast")
    assert job.diagram_mode == "ast"


@pytest.mark.asyncio
async def test_get_job_returns_diagram_mode():
    job = await database.create_job("int f(){}", diagram_mode="llm")
    retrieved = await database.get_job(job.job_id)
    assert retrieved.diagram_mode == "llm"


@pytest.mark.asyncio
async def test_create_job_diagram_mode_default_none():
    job = await database.create_job("int f(){}")
    assert job.diagram_mode is None
    retrieved = await database.get_job(job.job_id)
    assert retrieved.diagram_mode is None
