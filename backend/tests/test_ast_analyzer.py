"""Tests for ast_analyzer.find_functions — TC-AA-01 through TC-AA-08."""

from app.ast_analyzer import find_functions


def test_single_function():
    """TC-AA-01"""
    code = "int add(int a, int b) { return a + b; }"
    result = find_functions(code)
    assert len(result) == 1
    assert result[0]["name"] == "add"


def test_multiple_functions():
    """TC-AA-02"""
    code = "int foo(void) { return 1; }\nvoid bar(int x) { x++; }"
    result = find_functions(code)
    assert len(result) == 2
    names = [r["name"] for r in result]
    assert names == ["foo", "bar"]


def test_no_functions_struct_only():
    """TC-AA-03"""
    code = "struct Point { int x; int y; };"
    result = find_functions(code)
    assert result == []


def test_empty_string():
    """TC-AA-04"""
    result = find_functions("")
    assert result == []


def test_complex_return_type():
    """TC-AA-05"""
    code = "struct Node *create_node(int val) { return NULL; }"
    result = find_functions(code)
    assert len(result) == 1
    assert result[0]["name"] == "create_node"


def test_static_function():
    """TC-AA-06"""
    code = "static int helper(int n) { return n * 2; }"
    result = find_functions(code)
    assert len(result) == 1
    assert result[0]["name"] == "helper"


def test_result_keys():
    """TC-AA-07"""
    code = "int f(void) { return 0; }"
    result = find_functions(code)
    assert len(result) == 1
    assert set(result[0].keys()) == {"name", "code"}


def test_code_captures_full_definition():
    """TC-AA-08"""
    code = "int sum(int a, int b) {\n    int result = a + b;\n    return result;\n}"
    result = find_functions(code)
    assert result[0]["code"].startswith("int sum")
    assert "return result" in result[0]["code"]
