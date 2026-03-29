"""Tests for worker._process_job — TC-WK-01 through TC-WK-08."""

import os
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from app.models import JobStatus, Job, FunctionResult


MOCK_FUNCTIONS = [
    {"name": "f", "code": "int f(void) { return 0; }"},
    {"name": "g", "code": "void g(void) { }"},
]


def _make_job(code="int f(void) { return 0; }"):
    return Job(job_id="test-id", code=code)


def _make_db_mock(job):
    """Create a mock database module. get_job returns a coroutine returning the job."""
    db = MagicMock()
    db.get_job = AsyncMock(return_value=job)
    db.update_job_status = AsyncMock()
    db.update_job_counts = AsyncMock()
    db.add_function_result = AsyncMock()
    return db


def _make_loop_mock():
    """Create a real event loop to satisfy run_coroutine_threadsafe."""
    loop = asyncio.new_event_loop()
    import threading
    t = threading.Thread(target=loop.run_forever, daemon=True)
    t.start()
    return loop


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_status_transitions(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-01"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    # Check that status was set to RUNNING then COMPLETED
    calls = mock_db.update_job_status.await_args_list
    assert len(calls) >= 2
    assert calls[0].args == (job.job_id, JobStatus.RUNNING)
    assert calls[-1].args == (job.job_id, JobStatus.COMPLETED)

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_total_functions_set(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-02"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = MOCK_FUNCTIONS
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    # First update_job_counts call should set total_functions=2
    first_counts_call = mock_db.update_job_counts.await_args_list[0]
    assert first_counts_call.kwargs.get("total_functions") == 2 or first_counts_call.args == (job.job_id,) and first_counts_call.kwargs.get("total_functions") == 2

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_processed_functions_increments(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-03"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = MOCK_FUNCTIONS
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    # Should have update_job_counts calls for processed_functions=1 and processed_functions=2
    proc_calls = [c for c in mock_db.update_job_counts.await_args_list if c.kwargs.get("processed_functions") is not None]
    assert len(proc_calls) == 2

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_results_contain_function_result(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-04"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_db.add_function_result.assert_awaited_once()
    call_args = mock_db.add_function_result.await_args
    assert call_args.args[2] == "f"  # name

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_exception_marks_failed(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-05"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.side_effect = RuntimeError("parse error")

    from app.worker import _process_job
    _process_job(job.job_id)

    # Last update_job_status should be FAILED with error_message
    last_call = mock_db.update_job_status.await_args_list[-1]
    assert last_call.args[1] == JobStatus.FAILED
    assert last_call.kwargs.get("error_message") == "parse error"

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_broadcast_order(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-06"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    broadcasts = []

    with patch("app.worker._broadcast", side_effect=lambda jid, data: broadcasts.append(data)):
        from app.worker import _process_job
        _process_job(job.job_id)

    types = [b["type"] for b in broadcasts]
    assert types == ["start", "progress", "complete"]

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.DIAGRAM_MODE", "ast")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_ast_mode_uses_ast_mermaid(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-07"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_am.generate.assert_called_once()
    mock_llm.generate.assert_not_called()

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.DIAGRAM_MODE", "llm")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_llm_mode_uses_llm_client(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-08"""
    job = _make_job()
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_llm.generate_stream.return_value = iter([("tok", "tok")])
    mock_llm._clean_response.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c, model=None: m

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_llm.generate_stream.assert_called_once()
    mock_am.generate.assert_not_called()

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.DIAGRAM_MODE", "llm")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_per_job_ast_overrides_global_llm(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-09: Per-job diagram_mode='ast' overrides global DIAGRAM_MODE='llm'."""
    job = _make_job()
    job.diagram_mode = "ast"
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_am.generate.assert_called_once()
    mock_llm.generate_stream.assert_not_called()

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.DIAGRAM_MODE", "ast")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_per_job_llm_overrides_global_ast(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-10: Per-job diagram_mode='llm' overrides global DIAGRAM_MODE='ast'."""
    job = _make_job()
    job.diagram_mode = "llm"
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_llm.generate_stream.return_value = iter([("tok", "tok")])
    mock_llm._clean_response.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c, model=None: m

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_llm.generate_stream.assert_called_once()
    mock_am.generate.assert_not_called()

    loop.call_soon_threadsafe(loop.stop)


@patch("app.worker.DIAGRAM_MODE", "ast")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.database")
def test_none_diagram_mode_falls_back_to_global(mock_db, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-11: Job with diagram_mode=None falls back to global DIAGRAM_MODE."""
    job = _make_job()
    job.diagram_mode = None
    mock_db.get_job = AsyncMock(return_value=job)
    mock_db.update_job_status = AsyncMock()
    mock_db.update_job_counts = AsyncMock()
    mock_db.add_function_result = AsyncMock()
    loop = _make_loop_mock()
    mock_ctx.get_loop.return_value = loop

    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"

    from app.worker import _process_job
    _process_job(job.job_id)

    # Global is "ast", so AST path should be used
    mock_am.generate.assert_called_once()
    mock_llm.generate_stream.assert_not_called()

    loop.call_soon_threadsafe(loop.stop)
