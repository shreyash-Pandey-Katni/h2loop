"""Tests for code_signals — TC-CS-01 through TC-CS-15."""

from app.code_signals import extract, format_for_prompt


# ── Signal 1: Signature ──────────────────────────────────────────────────

def test_signature_simple():
    """TC-CS-01"""
    sig = extract("int add(int a, int b) { return a + b; }")
    assert sig.return_type == "int"
    assert sig.func_name == "add"
    assert sig.params == ["int a", "int b"]


def test_signature_void_params():
    """TC-CS-02"""
    sig = extract("void reset(void) { }")
    assert sig.return_type == "void"
    assert sig.func_name == "reset"
    assert sig.params == []


def test_signature_pointer_return():
    """TC-CS-03"""
    sig = extract("char* get_name(int id) { return 0; }")
    assert "char" in sig.return_type
    assert sig.func_name == "get_name"


# ── Signal 2: Keyword census ─────────────────────────────────────────────

def test_keyword_counts():
    """TC-CS-04"""
    code = """int f(int x) {
        if (x > 0) { return 1; }
        else if (x < 0) { return -1; }
        else { return 0; }
    }"""
    sig = extract(code)
    assert sig.keyword_counts.get("if") == 2
    assert sig.keyword_counts.get("else") == 2
    assert sig.keyword_counts.get("return") == 3


def test_keyword_counts_loops():
    """TC-CS-05"""
    code = """void f(int n) {
        for (int i = 0; i < n; i++) {
            while (i > 0) { break; }
        }
    }"""
    sig = extract(code)
    assert sig.keyword_counts.get("for") == 1
    assert sig.keyword_counts.get("while") == 1
    assert sig.keyword_counts.get("break") == 1


# ── Signal 3: Nesting depth ──────────────────────────────────────────────

def test_nesting_depth_flat():
    """TC-CS-06"""
    sig = extract("void f(void) { int x = 0; }")
    assert sig.max_nesting == 0


def test_nesting_depth_nested():
    """TC-CS-07"""
    code = "void f(int x) { if (x) { if (x > 1) { while (x) { x--; } } } }"
    sig = extract(code)
    assert sig.max_nesting == 3


# ── Signal 5: Function calls ─────────────────────────────────────────────

def test_func_calls():
    """TC-CS-08"""
    code = 'void f(void) { printf("hi"); foo(1); bar(2, 3); }'
    sig = extract(code)
    assert "foo" in sig.func_calls
    assert "bar" in sig.func_calls


# ── Signal 6: Early exits ────────────────────────────────────────────────

def test_early_exit_guard():
    """TC-CS-09"""
    code = """int f(int* p) {
        if (p == NULL) return -1;
        return *p;
    }"""
    sig = extract(code)
    assert sig.early_exits >= 1


# ── Signal 7: Loop bounds ────────────────────────────────────────────────

def test_loop_bounds():
    """TC-CS-10"""
    code = "void f(int n) { for (int i = 0; i < n; i++) { } }"
    sig = extract(code)
    assert len(sig.loop_bounds) == 1
    assert "i < n" in sig.loop_bounds[0]


# ── Signal 8: Switch cases ───────────────────────────────────────────────

def test_switch_cases():
    """TC-CS-11"""
    code = """void f(int x) {
        switch (x) {
            case 1: break;
            case 2: break;
            default: break;
        }
    }"""
    sig = extract(code)
    assert len(sig.switch_cases) == 1
    assert "1" in sig.switch_cases[0]
    assert "2" in sig.switch_cases[0]
    assert "default" in sig.switch_cases[0]


# ── Signal 9: Ternary operators ──────────────────────────────────────────

def test_ternary():
    """TC-CS-12"""
    code = "int f(int x) { return x > 0 ? x : -x; }"
    sig = extract(code)
    assert sig.ternary_count >= 1


# ── Signal 10: Statement count ───────────────────────────────────────────

def test_statement_count():
    """TC-CS-13"""
    code = "void f(void) { int a = 1; int b = 2; int c = a + b; }"
    sig = extract(code)
    assert sig.statement_count == 3


# ── Signal 11: Macros ────────────────────────────────────────────────────

def test_macros_detected():
    """TC-CS-14"""
    code = "#define MAX 100\nvoid f(void) { int x = MAX; }"
    sig = extract(code)
    assert sig.has_macros is True


def test_no_macros():
    sig = extract("void f(void) { int x = 0; }")
    assert sig.has_macros is False


# ── Signal 12: String literals ───────────────────────────────────────────

def test_string_literals():
    """TC-CS-15"""
    code = 'void f(void) { printf("hello %d", x); puts("world"); }'
    sig = extract(code)
    assert "hello %d" in sig.string_literals
    assert "world" in sig.string_literals


# ── format_for_prompt ────────────────────────────────────────────────────

def test_format_contains_analysis_header():
    sig = extract("int add(int a, int b) { return a + b; }")
    text = format_for_prompt(sig)
    assert "[CODE ANALYSIS]" in text
    assert "add" in text
    assert "return=1" in text or "return" in text


def test_format_includes_loop_info():
    code = "void f(int n) { for (int i = 0; i < n; i++) { } }"
    sig = extract(code)
    text = format_for_prompt(sig)
    assert "Loop 1" in text
    assert "i < n" in text


def test_format_includes_switch_info():
    code = """void f(int x) {
        switch (x) { case 1: break; case 2: break; default: break; }
    }"""
    sig = extract(code)
    text = format_for_prompt(sig)
    assert "Switch 1" in text


# ── Comments stripped ─────────────────────────────────────────────────────

def test_comments_stripped():
    """Comments should not affect any signal extraction."""
    code = """void f(void) {
        // this is a comment about if
        /* another comment with for and while */
        int x = 0;
    }"""
    sig = extract(code)
    # "if", "for", "while" from comments must NOT be counted
    assert sig.keyword_counts.get("if") is None
    assert sig.keyword_counts.get("for") is None
    assert sig.keyword_counts.get("while") is None
