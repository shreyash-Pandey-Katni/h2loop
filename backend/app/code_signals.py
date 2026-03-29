"""
Extract structural signals from C function source code using regex/NLP.

These signals are injected into the LLM prompt so the model knows the
expected flowchart topology *before* it starts generating Mermaid syntax.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# ── Keyword sets ──────────────────────────────────────────────────────────

_CONTROL_KEYWORDS = (
    "if", "else", "for", "while", "do", "switch", "case", "default",
    "return", "break", "continue", "goto",
)

_C_KEYWORDS = {
    "auto", "break", "case", "char", "const", "continue", "default", "do",
    "double", "else", "enum", "extern", "float", "for", "goto", "if",
    "inline", "int", "long", "register", "restrict", "return", "short",
    "signed", "sizeof", "static", "struct", "switch", "typedef", "union",
    "unsigned", "void", "volatile", "while", "_Bool", "_Complex", "_Imaginary",
    "printf", "scanf", "malloc", "calloc", "realloc", "free", "sizeof",
    "strlen", "strcmp", "strcpy", "strcat", "memcpy", "memset",
}

# ── Result dataclass ─────────────────────────────────────────────────────

@dataclass
class Signals:
    # 1. Function signature
    return_type: str = ""
    func_name: str = ""
    params: list[str] = field(default_factory=list)

    # 2. Control-flow keyword census
    keyword_counts: dict[str, int] = field(default_factory=dict)

    # 3. Max nesting depth
    max_nesting: int = 0

    # 4. Variable writes and reads
    var_writes: list[str] = field(default_factory=list)
    var_reads: list[str] = field(default_factory=list)

    # 5. Function calls
    func_calls: list[str] = field(default_factory=list)

    # 6. Early-exit guards
    early_exits: int = 0

    # 7. Loop bounds  (list of "init; cond; step" strings)
    loop_bounds: list[str] = field(default_factory=list)

    # 8. Switch-case labels
    switch_cases: list[list[str]] = field(default_factory=list)

    # 9. Ternary operators
    ternary_count: int = 0

    # 10. Statement count
    statement_count: int = 0

    # 11. Preprocessor macros present
    has_macros: bool = False

    # 12. String literals
    string_literals: list[str] = field(default_factory=list)


# ── Extraction ───────────────────────────────────────────────────────────

def _strip_comments(code: str) -> str:
    """Remove C comments (// and /* */) before analysis."""
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    return code


def _extract_signature(code: str, sig: Signals) -> None:
    """Signal 1: Parse return type, name, and params from function header."""
    m = re.match(
        r"^\s*(?:(?:static|inline|extern|const|unsigned|signed|long|short)\s+)*"
        r"([\w\s*]+?)\s+(\w+)\s*\(([^)]*)\)",
        code,
    )
    if not m:
        return
    sig.return_type = m.group(1).strip()
    sig.func_name = m.group(2).strip()
    raw_params = m.group(3).strip()
    if raw_params and raw_params != "void":
        sig.params = [p.strip() for p in raw_params.split(",")]


def _count_keywords(code: str, sig: Signals) -> None:
    """Signal 2: Count control-flow keywords."""
    for kw in _CONTROL_KEYWORDS:
        count = len(re.findall(rf"\b{kw}\b", code))
        if count:
            sig.keyword_counts[kw] = count


def _nesting_depth(code: str, sig: Signals) -> None:
    """Signal 3: Max brace-nesting depth (skip the outermost function body)."""
    depth = -1  # start at -1 so the function's own { } doesn't count
    max_d = 0
    in_string = False
    escape = False
    for ch in code:
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"' and not in_string:
            in_string = True
            continue
        if ch == '"' and in_string:
            in_string = False
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
            max_d = max(max_d, depth)
        elif ch == "}":
            depth -= 1
    sig.max_nesting = max(max_d, 0)


def _var_analysis(code: str, sig: Signals) -> None:
    """Signal 4: Variables that are written to and read."""
    # Writes: x = ..., x += ..., x++, x--, ++x, --x
    writes = set()
    for m in re.finditer(r"\b(\w+)\s*(?:[+\-*/%&|^]?=(?!=)|\+\+|--)", code):
        tok = m.group(1)
        if tok not in _C_KEYWORDS:
            writes.add(tok)
    for m in re.finditer(r"(?:\+\+|--)(\w+)", code):
        tok = m.group(1)
        if tok not in _C_KEYWORDS:
            writes.add(tok)
    # Declaration writes: int x = ...; or int x;
    for m in re.finditer(
        r"\b(?:int|char|float|double|long|short|unsigned|signed|void)\s+\*?\s*(\w+)",
        code,
    ):
        tok = m.group(1)
        if tok not in _C_KEYWORDS:
            writes.add(tok)
    sig.var_writes = sorted(writes)

    # Reads: all identifiers that appear in the code minus keywords and writes-only
    all_ids = set(re.findall(r"\b([a-zA-Z_]\w*)\b", code))
    reads = all_ids - _C_KEYWORDS - {sig.func_name} if sig.func_name else all_ids - _C_KEYWORDS
    sig.var_reads = sorted(reads)


def _func_calls(code: str, sig: Signals) -> None:
    """Signal 5: Function/subroutine calls."""
    calls = set()
    for m in re.finditer(r"\b(\w+)\s*\(", code):
        name = m.group(1)
        if name not in _C_KEYWORDS and name != sig.func_name:
            calls.add(name)
    sig.func_calls = sorted(calls)


def _early_exits(code: str, sig: Signals) -> None:
    """Signal 6: Count early-exit guard clauses (if (...) return at top of body)."""
    # Find body start
    brace = code.find("{")
    if brace < 0:
        return
    body = code[brace + 1:]
    # Look for if(...) { return ... } or if(...) return ... at the start
    count = 0
    for m in re.finditer(r"\bif\s*\([^)]+\)\s*\{?\s*return\b", body):
        # Only count if it appears before any non-guard statement
        prefix = body[:m.start()].strip()
        if not prefix or all(c in " \t\n{}" for c in prefix):
            count += 1
        else:
            break
    sig.early_exits = count


def _loop_bounds(code: str, sig: Signals) -> None:
    """Signal 7: Extract for-loop headers as 'init; cond; step'."""
    for m in re.finditer(r"\bfor\s*\(([^)]+)\)", code):
        sig.loop_bounds.append(m.group(1).strip())


def _switch_cases(code: str, sig: Signals) -> None:
    """Signal 8: Extract case labels per switch block."""
    # Find each switch body
    for sm in re.finditer(r"\bswitch\s*\([^)]+\)\s*\{", code):
        start = sm.end()
        depth = 1
        pos = start
        while pos < len(code) and depth > 0:
            if code[pos] == "{":
                depth += 1
            elif code[pos] == "}":
                depth -= 1
            pos += 1
        block = code[start:pos - 1]
        labels = re.findall(r"\bcase\s+([^:]+):", block)
        labels = [lb.strip() for lb in labels]
        if re.search(r"\bdefault\s*:", block):
            labels.append("default")
        if labels:
            sig.switch_cases.append(labels)


def _ternary_ops(code: str, sig: Signals) -> None:
    """Signal 9: Count ternary (?:) operators."""
    # Naive: count ? that are followed (eventually) by :
    sig.ternary_count = len(re.findall(r"\?[^?:]+:", code))


def _statement_count(code: str, sig: Signals) -> None:
    """Signal 10: Approximate statement count via semicolons outside for-headers."""
    # Remove for-loop headers first
    cleaned = re.sub(r"\bfor\s*\([^)]+\)", "FOR_PLACEHOLDER", code)
    sig.statement_count = cleaned.count(";")


def _macros(code: str, sig: Signals) -> None:
    """Signal 11: Detect preprocessor directives."""
    sig.has_macros = bool(re.search(r"^\s*#\s*(?:define|ifdef|ifndef|if|endif|include)", code, re.MULTILINE))


def _string_literals(code: str, sig: Signals) -> None:
    """Signal 12: Extract string literal contents."""
    sig.string_literals = re.findall(r'"((?:[^"\\]|\\.)*)"', code)


# ── Public API ───────────────────────────────────────────────────────────

def extract(func_code: str) -> Signals:
    """Run all signal extractors on a C function string."""
    sig = Signals()
    clean = _strip_comments(func_code)

    _extract_signature(clean, sig)
    _count_keywords(clean, sig)
    _nesting_depth(clean, sig)
    _var_analysis(clean, sig)
    _func_calls(clean, sig)
    _early_exits(clean, sig)
    _loop_bounds(clean, sig)
    _switch_cases(clean, sig)
    _ternary_ops(clean, sig)
    _statement_count(clean, sig)
    _macros(func_code, sig)  # macros need original (# lines)
    _string_literals(clean, sig)

    return sig


def format_for_prompt(sig: Signals) -> str:
    """Format extracted signals into a concise text block for LLM injection."""
    lines = ["[CODE ANALYSIS]"]

    # Signature
    params_str = ", ".join(sig.params) if sig.params else "void"
    lines.append(f"Signature: {sig.return_type} {sig.func_name}({params_str})")

    # Keyword census
    if sig.keyword_counts:
        kw_parts = [f"{k}={v}" for k, v in sig.keyword_counts.items()]
        lines.append(f"Control flow: {', '.join(kw_parts)}")

    lines.append(f"Nesting depth: {sig.max_nesting}")
    lines.append(f"Statements: ~{sig.statement_count}")

    # Early exits
    if sig.early_exits:
        lines.append(f"Early-exit guards: {sig.early_exits}")

    # Loop bounds
    for i, lb in enumerate(sig.loop_bounds, 1):
        lines.append(f"Loop {i}: for ({lb})")

    # Switch cases
    for i, cases in enumerate(sig.switch_cases, 1):
        lines.append(f"Switch {i} branches: {', '.join(cases)}")

    # Ternaries
    if sig.ternary_count:
        lines.append(f"Ternary operators: {sig.ternary_count} (need diamond nodes)")

    # Function calls
    if sig.func_calls:
        lines.append(f"Calls: {', '.join(sig.func_calls)}")

    # String literals (useful for labelling I/O nodes)
    if sig.string_literals:
        truncated = [s[:30] for s in sig.string_literals[:5]]
        lines.append(f"Strings: {truncated}")

    # Variables
    if sig.var_writes:
        lines.append(f"Modified vars: {', '.join(sig.var_writes[:10])}")

    # Macros warning
    if sig.has_macros:
        lines.append("WARNING: Preprocessor macros present — some logic may be hidden")

    return "\n".join(lines)
