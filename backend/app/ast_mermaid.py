"""
Manual AST traversal to generate Mermaid flowchart syntax from a C function.

Uses ast-grep-py to walk the tree-sitter C AST and emits flowchart TD nodes
for: function entry/exit, if/else branching, for/while/do-while loops,
return statements, break/continue, and generic process nodes.

Design:
  - prev: list[tuple[int, str | None]] — open paths entering the next node.
    Each entry is (source_node_id, edge_label). Label is None for plain edges,
    "Yes"/"No" for condition branches.
  - Every emit function returns the same prev type representing its exit points.
    An empty list means all paths are terminal (every branch returned/broke).
  - counter: itertools.count passed through all calls — fresh per generate() call.
"""

from __future__ import annotations

import itertools
from ast_grep_py import SgRoot, SgNode

# Type alias: list of (source_node_id, edge_label_or_None)
Prev = list[tuple[int, str | None]]


def generate(fn: dict) -> str:
    """
    Entry point. fn = {"name": str, "code": str}.
    Returns a complete Mermaid flowchart TD string.
    """
    counter = itertools.count(1)
    lines: list[str] = ["flowchart TD"]

    root = SgRoot(fn["code"], "c")
    func_node = root.root().find(kind="function_definition")
    if not func_node:
        sid = next(counter)
        lines.append(f'    N{sid}(["{_escape(fn["name"])}"])')
        return "\n".join(lines)

    start_id = next(counter)
    lines.append(f'    N{start_id}(["{_escape(fn["name"])}"])')

    body = func_node.field("body")  # compound_statement
    stmts = _body_stmts(body)
    exits = _traverse(stmts, [(start_id, None)], lines, counter)

    if exits:
        end_id = next(counter)
        lines.append(f'    N{end_id}([End])')
        _connect(lines, exits, end_id)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Traversal
# ---------------------------------------------------------------------------

def _traverse(
    stmts: list[SgNode],
    prev: Prev,
    lines: list[str],
    counter,
) -> Prev:
    """Iterate statements sequentially, threading prev through each."""
    current = prev
    for stmt in stmts:
        if not current:
            break  # all paths terminal — remaining stmts are unreachable
        current = _emit_stmt(stmt, current, lines, counter)
    return current


def _emit_stmt(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """Dispatch to the right emitter based on node kind."""
    kind = stmt.kind()
    if kind == "if_statement":
        return _emit_if(stmt, prev, lines, counter)
    if kind in ("for_statement", "while_statement", "do_statement"):
        return _emit_loop(stmt, prev, lines, counter, kind)
    if kind == "switch_statement":
        return _emit_switch(stmt, prev, lines, counter)
    if kind == "return_statement":
        return _emit_return(stmt, prev, lines, counter)
    if kind in ("break_statement", "continue_statement"):
        return _emit_jump(stmt, prev, lines, counter)
    if kind == "comment":
        return prev  # skip comments — not part of control flow
    if kind == "compound_statement":
        # Naked block — recurse without emitting a node
        return _traverse(_body_stmts(stmt), prev, lines, counter)
    # Everything else: expression_statement, declaration, call_expression, etc.
    return _emit_process(stmt, prev, lines, counter)


# ---------------------------------------------------------------------------
# Emitters
# ---------------------------------------------------------------------------


def _emit_process(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """Rectangle node for generic statements."""
    nid = next(counter)
    label = _escape(stmt.text())
    lines.append(f'    N{nid}["{label}"]')
    _connect(lines, prev, nid)
    return [(nid, None)]


def _emit_return(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """Stadium terminal node for return statements."""
    nid = next(counter)
    label = _escape(stmt.text())
    lines.append(f'    N{nid}(["{label}"])')
    _connect(lines, prev, nid)
    return []  # terminal — no exits


def _emit_jump(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """Stadium terminal node for break/continue."""
    nid = next(counter)
    label = stmt.text().strip().rstrip(";")
    lines.append(f'    N{nid}(["{label}"])')
    _connect(lines, prev, nid)
    return []  # terminal


def _emit_if(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """
    Diamond node for the condition, then/else branches, invisible join node.

    Tree-sitter C structure:
      if_statement
        field("condition")    → parenthesized_expression
        field("consequence")  → compound_statement | any statement
        field("alternative")  → else_clause (optional)
          else_clause
            children()[0]     → compound_statement | if_statement | any statement
    """
    # 1. Condition diamond
    cond_id = next(counter)
    cond_text = _escape(stmt.field("condition").text())
    lines.append(f'    N{cond_id}{{"{cond_text}"}}')
    _connect(lines, prev, cond_id)

    # 2. Then branch
    consequence = stmt.field("consequence")
    if consequence.kind() == "compound_statement":
        then_stmts = _body_stmts(consequence)
    else:
        then_stmts = [consequence]
    then_exits = _traverse(then_stmts, [(cond_id, "Yes")], lines, counter)

    # 3. Else branch
    alternative = stmt.field("alternative")  # else_clause node or None
    if alternative is not None:
        alt_children = [c for c in alternative.children() if c.is_named()]
        alt_node = alt_children[0] if alt_children else None
        if alt_node is None:
            else_exits: Prev = [(cond_id, "No")]
        elif alt_node.kind() == "compound_statement":
            else_exits = _traverse(_body_stmts(alt_node), [(cond_id, "No")], lines, counter)
        elif alt_node.kind() == "if_statement":
            # else if → recurse into _emit_if
            else_exits = _emit_if(alt_node, [(cond_id, "No")], lines, counter)
        else:
            else_exits = _emit_stmt(alt_node, [(cond_id, "No")], lines, counter)
    else:
        # No else: the "No" edge is an open exit
        else_exits = [(cond_id, "No")]

    # 4. Merge all open exits into an invisible join node
    all_exits = then_exits + else_exits
    if not all_exits:
        return []  # every branch returned — nothing to continue

    join_id = next(counter)
    lines.append(f'    N{join_id}[ ]')
    _connect(lines, all_exits, join_id)
    return [(join_id, None)]


def _emit_loop(
    stmt: SgNode, prev: Prev, lines: list[str], counter, kind: str
) -> Prev:
    """
    Hexagon node for loop condition with a back-edge from the body's exit points.
    Returns [(cond_id, "No")] — the path that exits the loop.

    Uses hexagon shape {{"..."}} to distinguish loops from if-condition diamonds.

    for_statement:  simplified — show for(...) header as the condition label.
    while_statement: field("condition") is the loop condition.
    do_statement:   body executes first; condition is checked after.
    """
    if kind == "while_statement":
        cond_id = next(counter)
        cond_text = _escape(stmt.field("condition").text())
        lines.append(f'    N{cond_id}{{{{"{cond_text}"}}}}')
        _connect(lines, prev, cond_id)

        body = stmt.field("body")
        body_stmts = _body_stmts(body) if body.kind() == "compound_statement" else [body]
        body_exits = _traverse(body_stmts, [(cond_id, "Yes")], lines, counter)
        _connect(lines, body_exits, cond_id)  # back-edge
        return [(cond_id, "No")]

    if kind == "for_statement":
        # Show the full for(...) header as the condition label (simplified)
        raw = stmt.text()
        header = raw.split("{")[0].strip()
        cond_id = next(counter)
        lines.append(f'    N{cond_id}{{{{"{_escape(header)}"}}}}')
        _connect(lines, prev, cond_id)

        body = stmt.field("body")
        body_stmts = _body_stmts(body) if body.kind() == "compound_statement" else [body]
        body_exits = _traverse(body_stmts, [(cond_id, "Yes")], lines, counter)
        _connect(lines, body_exits, cond_id)  # back-edge
        return [(cond_id, "No")]

    # do_statement: body runs first, condition checked after
    body = stmt.field("body")
    body_stmts = _body_stmts(body) if body.kind() == "compound_statement" else [body]
    body_exits = _traverse(body_stmts, prev, lines, counter)

    cond_id = next(counter)
    cond_text = _escape(stmt.field("condition").text())
    lines.append(f'    N{cond_id}{{{{"{cond_text}"}}}}')
    _connect(lines, body_exits, cond_id)

    # Yes → loop back. We don't track the first body node ID so we self-loop
    # on the condition as a simplification (deferred to next iteration).
    lines.append(f'    N{cond_id} -->|Yes| N{cond_id}')
    return [(cond_id, "No")]


def _emit_switch(stmt: SgNode, prev: Prev, lines: list[str], counter) -> Prev:
    """
    Diamond node for the switch expression, then one branch per case/default.

    Tree-sitter C structure:
      switch_statement
        field("condition")  → parenthesized_expression
        field("body")       → compound_statement containing case_statement children

    Fallthrough cases (empty body) are merged into the next case's label.
    Break statements within a case are terminal for that branch.
    """
    # 1. Switch diamond
    switch_id = next(counter)
    switch_text = "switch " + _escape(stmt.field("condition").text())
    lines.append(f'    N{switch_id}{{"{switch_text}"}}')
    _connect(lines, prev, switch_id)

    # 2. Collect cases, merging fallthrough labels
    sw_body = stmt.field("body")
    cases = [c for c in sw_body.children() if c.is_named() and c.kind() == "case_statement"]

    all_exits: Prev = []
    pending_labels: list[str] = []  # fallthrough labels accumulated

    for case_node in cases:
        # Determine label for this case
        is_default = case_node.text().strip().startswith("default")
        if is_default:
            pending_labels.append("default")
        else:
            val = case_node.field("value")
            pending_labels.append(val.text() if val else "?")

        # Get the body statements (skip the value literal and case label children)
        skip_kinds = {"number_literal", "string_literal", "char_literal", "identifier"}
        body_children = [
            s for s in (case_node.children() or [])
            if s.is_named() and s.kind() not in skip_kinds
        ]

        # If no body statements, this is a fallthrough — accumulate label and continue
        if not body_children:
            continue

        # Build the edge label from accumulated labels
        edge_label = ", ".join(pending_labels)
        pending_labels = []

        # Traverse the case body
        case_exits = _traverse(body_children, [(switch_id, edge_label)], lines, counter)
        all_exits.extend(case_exits)

    # Handle any trailing fallthrough labels with no body
    if pending_labels:
        edge_label = ", ".join(pending_labels)
        all_exits.append((switch_id, edge_label))

    # 3. Merge all open exits into an invisible join node
    if not all_exits:
        return []

    join_id = next(counter)
    lines.append(f'    N{join_id}[ ]')
    _connect(lines, all_exits, join_id)
    return [(join_id, None)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _connect(lines: list[str], prev: Prev, target_id: int) -> None:
    """Emit one edge per open path into target_id."""
    for src_id, label in prev:
        arrow = f" -->|{label}|" if label else " -->"
        lines.append(f"    N{src_id}{arrow} N{target_id}")


def _body_stmts(compound: SgNode) -> list[SgNode]:
    """Return all named children of a compound_statement block."""
    return [c for c in compound.children() if c.is_named()]


def _escape(text: str) -> str:
    """Collapse whitespace, truncate to 40 chars, escape double quotes."""
    text = " ".join(text.split())
    if len(text) > 40:
        text = text[:37] + "..."
    return text.replace('"', "'")
