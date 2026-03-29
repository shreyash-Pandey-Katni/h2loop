"""Tests for worker._process_job — TC-WK-01 through TC-WK-08."""

import os
import pytest
from unittest.mock import patch, MagicMock, call
from app.models import JobStore, JobStatus, FunctionResult


def _make_store_with_job(code="int f(void) { return 0; }"):
    store = JobStore()
    job = store.create_job(code)
    return store, job


MOCK_FUNCTIONS = [
    {"name": "f", "code": "int f(void) { return 0; }"},
    {"name": "g", "code": "void g(void) { }"},
]


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_status_transitions(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-01"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    assert job.status == JobStatus.COMPLETED


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_total_functions_set(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-02"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = MOCK_FUNCTIONS
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    assert job.total_functions == 2


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_processed_functions_increments(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-03"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = MOCK_FUNCTIONS
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    assert job.processed_functions == 2


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_results_contain_function_result(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-04"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    assert len(job.results) == 1
    assert isinstance(job.results[0], FunctionResult)
    assert job.results[0].name == "f"


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_exception_marks_failed(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-05"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.side_effect = RuntimeError("parse error")
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    assert job.status == JobStatus.FAILED
    assert job.error_message == "parse error"


@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_broadcast_order(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-06"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m

    broadcasts = []
    mock_ctx.get_loop.return_value = None

    with patch("app.worker._broadcast", side_effect=lambda jid, data: broadcasts.append(data)):
        from app.worker import _process_job
        _process_job(job.job_id)

    types = [b["type"] for b in broadcasts]
    assert types == ["start", "progress", "complete"]


@patch("app.worker.DIAGRAM_MODE", "ast")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_ast_mode_uses_ast_mermaid(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-07"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_am.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_am.generate.assert_called_once()
    mock_llm.generate.assert_not_called()


@patch("app.worker.DIAGRAM_MODE", "llm")
@patch("app.worker.context")
@patch("app.worker.mermaid_validator")
@patch("app.worker.ast_mermaid")
@patch("app.worker.llm_client")
@patch("app.worker.ast_analyzer")
@patch("app.worker.job_store")
def test_llm_mode_uses_llm_client(mock_store, mock_aa, mock_llm, mock_am, mock_mv, mock_ctx):
    """TC-WK-08"""
    store, job = _make_store_with_job()
    mock_store.get_job.return_value = job
    mock_store._lock = store._lock
    mock_aa.find_functions.return_value = [MOCK_FUNCTIONS[0]]
    mock_llm.generate.return_value = "flowchart TD\n    N1 --> N2"
    mock_mv.validate_and_fix.side_effect = lambda m, c: m
    mock_ctx.get_loop.return_value = None

    from app.worker import _process_job
    _process_job(job.job_id)

    mock_llm.generate.assert_called_once()
    mock_am.generate.assert_not_called()
