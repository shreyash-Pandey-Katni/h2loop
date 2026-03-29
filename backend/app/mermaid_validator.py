import re
from app import llm_client

# Validate that the generated Mermaid syntax is correct by checking for the header and basic structure.
_HEADER = re.compile(r'^flowchart\s+(TD|LR|BT|RL|TB)\b', re.IGNORECASE)

# Valid node shape patterns:  A[..] A{..} A(..) A([..]) A((..))
_NODE_DEF = re.compile(r'^\s*\w+(\[.*?\]|\{.*?\}|\(.*?\)|\(\[.*?\]\)|\(\(.*?\)\))\s*$')

# Valid edge patterns: --> --- --o --x ==> with optional |label|
_EDGE = re.compile(r'\w+\s*(-->|---|\-\-[ox]|==>|~~>)(\|.*?\|)?\s*\w+')

def _check_header(text: str) -> tuple[bool, str]:
    if not _HEADER.match(text):
        return False, "Missing or invalid flowchart header"
    return True, ""

def _get_content_lines(text: str) -> tuple[list[str], tuple[bool, str]]:
    lines = [l for l in text.splitlines()[1:] if l.strip() and not l.strip().startswith('%')]
    if not lines:
        return [], (False, "No content after header")
    return lines, (True, "")

def _check_string_literals(lines: list[str]) -> tuple[bool, str]:
    for line in lines:
        stripped = line.replace('\\"', '').replace("\\'", '')
        if stripped.count('"') % 2 != 0:
            return False, f"Unclosed string literal: {line.strip()}"
    return True, ""

def _check_edge_definitions(lines: list[str]) -> tuple[bool, str]:
    if not any(_EDGE.search(l) for l in lines):
        return False, "No edge definitions found"
    return True, ""

def _check_balanced_brackets(lines: list[str]) -> tuple[bool, str]:
    for line in lines:
        if line.count('[') != line.count(']'):
            return False, f"Unbalanced brackets: {line.strip()}"
        if line.count('(') != line.count(')'):
            return False, f"Unbalanced parentheses: {line.strip()}"
    return True, ""

def validate(mermaid: str) -> tuple[bool, str]:
    text = mermaid.strip()

    ok, msg = _check_header(text)
    if not ok:
        return False, msg

    lines, result = _get_content_lines(text)
    if not result[0]:
        return result

    ok, msg = _check_string_literals(lines)
    if not ok:
        return False, msg

    ok, msg = _check_edge_definitions(lines)
    if not ok:
        return False, msg

    ok, msg = _check_balanced_brackets(lines)
    if not ok:
        return False, msg

    return True, ""

def _fallback(fn_code: str) -> str:
    """Minimal valid flowchart when LLM output is unrecoverable."""
    # Extract function name from first line, e.g. "int foo(..." -> "foo"
    match = re.search(r'\b(\w+)\s*\(', fn_code)
    name = match.group(1) if match else "function"
    return f'flowchart TD\n    N1(["{name}"])\n    N1 --> N2(["End"])'


def validate_and_fix(mermaid: str, fn_code: str, max_retries: int = 2, model: str | None = None) -> str:
    if not mermaid or not mermaid.strip():
        return _fallback(fn_code)
    ok, msg = validate(mermaid)
    if ok:
        return mermaid
    for _ in range(max_retries):
        mermaid = llm_client.fix(mermaid, fn_code, error=msg, model=model)
        if not mermaid or not mermaid.strip():
            continue
        ok, msg = validate(mermaid)
        if ok:
            return mermaid
    # All retries exhausted — return a minimal valid diagram rather than broken syntax
    return _fallback(fn_code)