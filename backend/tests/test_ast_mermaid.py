"""Tests for ast_mermaid.generate — TC-AM-01 through TC-AM-18."""

import re
from app.ast_mermaid import generate
from app.mermaid_validator import validate


def _fn(name: str, code: str) -> dict:
    return {"name": name, "code": code}


# ---- Output format ---------------------------------------------------

def test_starts_with_flowchart_td():
    """TC-AM-01"""
    result = generate(_fn("f", "int f(void) { return 0; }"))
    assert result.startswith("flowchart TD")


def test_start_node_uses_function_name():
    """TC-AM-02"""
    result = generate(_fn("foo", "int foo(void) { return 0; }"))
    assert '(["foo"])' in result


def test_empty_body_has_end_node():
    """TC-AM-03"""
    result = generate(_fn("empty", "void empty(void) {}"))
    assert "([End])" in result


def test_return_is_terminal_no_end():
    """TC-AM-04"""
    result = generate(_fn("only_return", "int only_return(void) { return 42; }"))
    assert '(["return 42;"])' in result
    assert "([End])" not in result


# ---- If / else -------------------------------------------------------

def test_if_without_else():
    """TC-AM-05"""
    code = "void check(int x) { if (x > 0) { x = 0; } }"
    result = generate(_fn("check", code))
    assert "{" in result  # diamond node
    assert "-->|Yes|" in result
    assert "-->|No|" in result
    assert "[ ]" in result  # join node


def test_if_else_all_return():
    """TC-AM-06"""
    code = """int sign(int x) {
        if (x > 0) { return 1; }
        else { return -1; }
    }"""
    result = generate(_fn("sign", code))
    assert "-->|Yes|" in result
    assert "-->|No|" in result
    assert "([End])" not in result  # all paths return


def test_else_if_nested_diamonds():
    """TC-AM-07"""
    code = """int classify(int x) {
        if (x > 0) { return 1; }
        else if (x < 0) { return -1; }
        else { return 0; }
    }"""
    result = generate(_fn("classify", code))
    diamonds = re.findall(r'\{".+?"\}', result)
    assert len(diamonds) >= 2
    assert "([End])" not in result


# ---- Loops -----------------------------------------------------------

def test_while_loop_backedge():
    """TC-AM-08"""
    code = "void count(int n) { while (n > 0) { n--; } }"
    result = generate(_fn("count", code))
    assert "-->|Yes|" in result
    assert "-->|No|" in result
    # Condition node ID appears as both source and target (back-edge)
    cond_match = re.search(r'N(\d+)\{\{"', result)
    assert cond_match
    cond_id = f"N{cond_match.group(1)}"
    targets = re.findall(rf'-->\s*{cond_id}\b', result)
    assert len(targets) >= 1  # at least the back-edge


def test_for_loop_backedge():
    """TC-AM-09"""
    code = """int sum_n(int n) {
        int s = 0;
        for (int i = 0; i < n; i++) { s += i; }
        return s;
    }"""
    result = generate(_fn("sum_n", code))
    # for loop hexagon should have a back-edge
    cond_match = re.search(r'N(\d+)\{\{"', result)
    assert cond_match
    cond_id = f"N{cond_match.group(1)}"
    assert cond_id in result.split("-->")[-1] or result.count(cond_id) >= 3


def test_do_while():
    """TC-AM-10"""
    code = "void do_loop(int n) { do { n--; } while (n > 0); }"
    result = generate(_fn("do_loop", code))
    lines = result.strip().splitlines()
    # Find the first diamond (condition) and first rectangle (body)
    first_rect = None
    first_diamond = None
    for line in lines:
        if first_rect is None and re.search(r'N\d+\[".+"\]', line):
            first_rect = line
        if first_diamond is None and re.search(r'N\d+\{".+"\}', line):
            first_diamond = line
    # Body node should appear before condition diamond
    if first_rect and first_diamond:
        assert lines.index(first_rect) < lines.index(first_diamond)


def test_break_terminal():
    """TC-AM-11"""
    code = """void search(int n) {
        for (int i = 0; i < n; i++) {
            if (i == 5) { break; }
        }
    }"""
    result = generate(_fn("search", code))
    assert '(["break"])' in result


# ---- Text handling ---------------------------------------------------

def test_long_text_truncated():
    """TC-AM-12"""
    code = 'void f(void) { int very_long_variable_name_that_exceeds_limit = 123456789; }'
    result = generate(_fn("f", code))
    # Extract all labels inside node definitions
    labels = re.findall(r'"([^"]*)"', result)
    for label in labels:
        assert len(label) <= 43  # 40 + "..."


def test_double_quotes_escaped():
    """TC-AM-13"""
    code = 'void f(void) { printf("hello"); }'
    result = generate(_fn("f", code))
    # Inside node labels, double quotes should be replaced with single quotes
    node_labels = re.findall(r'\["(.*?)"\]', result)
    for label in node_labels:
        assert '"' not in label


def test_counter_resets_between_calls():
    """TC-AM-14"""
    fn1 = _fn("a", "void a(void) { return; }")
    fn2 = _fn("b", "void b(void) { return; }")
    r1 = generate(fn1)
    r2 = generate(fn2)
    assert "N1" in r1
    assert "N1" in r2


# ---- Complex / integration -------------------------------------------

def test_nested_if_inside_for():
    """TC-AM-15"""
    code = """void nested(int n) {
        for (int i = 0; i < n; i++) {
            if (i % 2 == 0) { i++; }
        }
    }"""
    result = generate(_fn("nested", code))
    # Hexagon for loop + diamond for if = at least 2 condition nodes
    conditions = re.findall(r'N\d+\{\{?"{1}', result)
    assert len(conditions) >= 2
    ok, _ = validate(result)
    assert ok


# ---- Comments --------------------------------------------------------

def test_comments_are_ignored():
    """TC-AM-16: Comments must not appear as flowchart nodes."""
    code = "void f(void) { // init counter\n    int x = 0; /* check bounds */ }"
    result = generate(_fn("f", code))
    assert "init counter" not in result
    assert "check bounds" not in result
    assert '[/"' not in result  # no parallelogram nodes


def test_comment_does_not_break_flow():
    """TC-AM-17: Comments between statements should not disrupt edges."""
    code = "void f(void) { int x = 0;\n    // step 2\n    x++; }"
    result = generate(_fn("f", code))
    # Two process rectangle nodes, no comment nodes
    rectangles = re.findall(r'N\d+\["', result)
    assert len(rectangles) >= 2
    assert "step 2" not in result
