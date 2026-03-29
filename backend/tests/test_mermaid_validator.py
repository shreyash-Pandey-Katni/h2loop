"""Tests for mermaid_validator — TC-MV-01 through TC-MV-12, TC-MVF-01 through TC-MVF-04, TC-SAN-01 through TC-SAN-05."""

from unittest.mock import patch, MagicMock
from app.mermaid_validator import validate, validate_and_fix, _sanitize_node_labels


# ---- validate() — valid cases ----------------------------------------

def test_valid_minimal():
    """TC-MV-01"""
    ok, msg = validate("flowchart TD\n    N1 --> N2")
    assert ok is True
    assert msg == ""


def test_valid_with_labels_and_shapes():
    """TC-MV-02"""
    mermaid = (
        "flowchart TD\n"
        '    N1(["start"]) --> N2{"x > 0"}\n'
        '    N2 -->|Yes| N3["do thing"]\n'
        "    N2 -->|No| N4([End])\n"
        "    N3 --> N4"
    )
    ok, msg = validate(mermaid)
    assert ok is True


def test_valid_all_directions():
    """TC-MV-03"""
    for direction in ("TD", "LR", "BT", "RL", "TB"):
        ok, _ = validate(f"flowchart {direction}\n    A --> B")
        assert ok is True, f"Failed for direction {direction}"


# ---- validate() — invalid cases -------------------------------------

def test_empty_string():
    """TC-MV-04"""
    ok, msg = validate("")
    assert ok is False
    assert "header" in msg.lower()


def test_graph_not_accepted():
    """TC-MV-05"""
    ok, msg = validate("graph TD\n    A --> B")
    assert ok is False


def test_invalid_direction():
    """TC-MV-06"""
    ok, msg = validate("flowchart XX\n    N1 --> N2")
    assert ok is False


def test_header_only_no_content():
    """TC-MV-07"""
    ok, msg = validate("flowchart TD")
    assert ok is False
    assert "content" in msg.lower()


def test_unclosed_string_literal():
    """TC-MV-08"""
    ok, msg = validate('flowchart TD\n    N1["unclosed --> N2')
    assert ok is False
    assert "unclosed" in msg.lower()


def test_no_edge_definitions():
    """TC-MV-09"""
    ok, msg = validate('flowchart TD\n    N1["only a node"]')
    assert ok is False
    assert "edge" in msg.lower()


def test_unbalanced_brackets():
    """TC-MV-10"""
    ok, msg = validate('flowchart TD\n    N1["text] --> N2')
    assert ok is False
    assert "bracket" in msg.lower() or "unclosed" in msg.lower()


def test_unbalanced_parentheses():
    """TC-MV-11"""
    ok, msg = validate('flowchart TD\n    N1("text --> N2\n    N2 --> N3')
    assert ok is False


def test_comments_ignored():
    """TC-MV-12"""
    mermaid = "flowchart TD\n    %% this is a comment\n    N1 --> N2"
    ok, _ = validate(mermaid)
    assert ok is True


# ---- validate_and_fix() ----------------------------------------------

@patch("app.mermaid_validator.llm_client")
def test_valid_input_no_llm_call(mock_llm):
    """TC-MVF-01"""
    valid = "flowchart TD\n    N1 --> N2"
    result = validate_and_fix(valid, "int f(){}")
    assert result == valid
    mock_llm.fix.assert_not_called()


@patch("app.mermaid_validator.llm_client")
def test_invalid_fixed_on_first_retry(mock_llm):
    """TC-MVF-02"""
    mock_llm.fix.return_value = "flowchart TD\n    A --> B"
    result = validate_and_fix("bad input", "int f(){}")
    assert result == "flowchart TD\n    A --> B"
    assert mock_llm.fix.call_count == 1


@patch("app.mermaid_validator.llm_client")
def test_invalid_fixed_on_second_retry(mock_llm):
    """TC-MVF-03"""
    mock_llm.fix.side_effect = [
        "still bad",  # first retry fails
        "flowchart TD\n    A --> B",  # second retry works
    ]
    result = validate_and_fix("bad input", "int f(){}")
    assert result == "flowchart TD\n    A --> B"
    assert mock_llm.fix.call_count == 2


@patch("app.mermaid_validator.llm_client")
def test_all_retries_fail_returns_fallback(mock_llm):
    """TC-MVF-04"""
    mock_llm.fix.return_value = "still bad"
    result = validate_and_fix("bad input", "int f(){}", max_retries=2)
    # When all retries fail, returns a minimal valid fallback diagram
    assert result.startswith("flowchart TD")
    assert mock_llm.fix.call_count == 2


@patch("app.mermaid_validator.llm_client")
def test_default_retries_is_three(mock_llm):
    """TC-MVF-05: default max_retries bumped to 3."""
    mock_llm.fix.return_value = "still bad"
    result = validate_and_fix("bad input", "int f(){}")
    assert result.startswith("flowchart TD")
    assert mock_llm.fix.call_count == 3


# ---- _sanitize_node_labels() -----------------------------------------

def test_sanitize_replaces_inner_double_quotes():
    """TC-SAN-01: double quotes inside ["..."] become single quotes."""
    line = 'flowchart TD\n    N1["printf(\\"hello\\")"]'
    result = _sanitize_node_labels(line)
    assert '"hello"' not in result
    assert "printf('hello')" in result


def test_sanitize_leaves_edges_untouched():
    """TC-SAN-02: edge lines pass through unchanged."""
    line = '    N1 --> N2'
    assert _sanitize_node_labels(line) == line


def test_sanitize_stadium_shape():
    """TC-SAN-03: (["..."]) labels are sanitized too."""
    line = '    N1(["return \\"val\\""])'
    result = _sanitize_node_labels(line)
    assert "return 'val'" in result


def test_sanitize_diamond_shape():
    """TC-SAN-04: {"..."} labels are sanitized."""
    line = '    N1{"x \\"==\\" 0"}'
    result = _sanitize_node_labels(line)
    assert "'=='" in result


def test_sanitize_full_flowchart():
    """TC-SAN-05: sanitizer fixes a real SLM failure pattern."""
    # Real failure: inner double quotes create odd quote count
    broken = (
        'flowchart TD\n'
        '    N1["printf(%.2f %s\\n", avg, status);"]\n'
        '    N1 --> N2["done"]'
    )
    ok_before, _ = validate(broken)
    assert ok_before is False
    # After sanitization, inner quotes become single quotes → passes
    fixed = _sanitize_node_labels(broken)
    ok_after, _ = validate(fixed)
    assert ok_after is True
