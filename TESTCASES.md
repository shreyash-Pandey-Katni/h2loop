# Test Case Document

Covers every module in the backend plus API-level and integration tests.
Each section lists the function under test, its inputs, expected outputs, and the assertion to make.

---

## 1. `ast_analyzer.py` — `find_functions(code)`

### TC-AA-01: Single function
**Input**
```c
int add(int a, int b) { return a + b; }
```
**Expected** `[{"name": "add", "code": "int add(int a, int b) { return a + b; }"}]`
**Assert** len == 1, result[0]["name"] == "add"

---

### TC-AA-02: Multiple functions
**Input**
```c
int foo(void) { return 1; }
void bar(int x) { x++; }
```
**Expected** list of 2 dicts with names `["foo", "bar"]`
**Assert** len == 2, names match in order

---

### TC-AA-03: No functions (struct only)
**Input**
```c
struct Point { int x; int y; };
```
**Expected** `[]`

---

### TC-AA-04: Empty string
**Input** `""`
**Expected** `[]`

---

### TC-AA-05: Complex return type
**Input**
```c
struct Node *create_node(int val) { return NULL; }
```
**Expected** name == `"create_node"`

---

### TC-AA-06: Static function
**Input**
```c
static int helper(int n) { return n * 2; }
```
**Expected** name == `"helper"`

---

### TC-AA-07: Each result has required keys
**Input** any valid C function
**Assert** every dict in result has exactly the keys `"name"` and `"code"`

---

### TC-AA-08: Function code captures full definition
**Input**
```c
int sum(int a, int b) {
    int result = a + b;
    return result;
}
```
**Assert** result[0]["code"] starts with `"int sum"` and contains `"return result"`

---

## 2. `ast_mermaid.py` — `generate(fn)`

All assertions apply to the string returned by `generate({"name": ..., "code": ...})`.

### TC-AM-01: Output always starts with `flowchart TD`
**Input** any valid C function
**Assert** `result.startswith("flowchart TD")`

---

### TC-AM-02: Start node uses function name
**Input** `{"name": "foo", "code": "int foo(void) { return 0; }"}`
**Assert** `'([\"foo\"])' in result` (stadium node with function name)

---

### TC-AM-03: Empty function body → START then END
**Input** `{"name": "empty", "code": "void empty(void) {}"}`
**Assert** result contains `([End])`

---

### TC-AM-04: Return statement → stadium terminal, no END node
**Input**
```c
int only_return(void) { return 42; }
```
**Assert** result contains `(["return 42;"])`, does NOT contain `([End])`

---

### TC-AM-05: if without else — diamond + join
**Input**
```c
void check(int x) {
    if (x > 0) {
        x = 0;
    }
}
```
**Assert**
- Contains `{` (diamond node for condition)
- Contains `-->|Yes|`
- Contains `-->|No|`
- Contains `[ ]` (invisible join)

---

### TC-AM-06: if/else — both branches
**Input**
```c
int sign(int x) {
    if (x > 0) {
        return 1;
    } else {
        return -1;
    }
}
```
**Assert**
- Contains `-->|Yes|` and `-->|No|`
- Contains two stadium terminal nodes
- Does NOT contain `([End])` (all paths return)

---

### TC-AM-07: else if — nested diamonds
**Input**
```c
int classify(int x) {
    if (x > 0) { return 1; }
    else if (x < 0) { return -1; }
    else { return 0; }
}
```
**Assert**
- Contains at least two `{` diamond nodes
- Contains `-->|Yes|` at least twice
- Does NOT contain `([End])`

---

### TC-AM-08: while loop — back-edge
**Input**
```c
void count(int n) {
    while (n > 0) {
        n--;
    }
}
```
**Assert**
- Contains `{` (condition diamond)
- Contains `-->|Yes|` and `-->|No|`
- The condition node ID appears as both source and target of edges (back-edge)

---

### TC-AM-09: for loop — back-edge
**Input**
```c
int sum_n(int n) {
    int s = 0;
    for (int i = 0; i < n; i++) {
        s += i;
    }
    return s;
}
```
**Assert**
- Contains `{` (loop condition)
- The condition node appears as both edge source and edge target

---

### TC-AM-10: do-while — body before condition
**Input**
```c
void do_loop(int n) {
    do {
        n--;
    } while (n > 0);
}
```
**Assert**
- Contains at least one rectangle process node before the condition diamond
- Contains the condition text in a diamond

---

### TC-AM-11: break inside loop — terminal node
**Input**
```c
void search(int n) {
    for (int i = 0; i < n; i++) {
        if (i == 5) { break; }
    }
}
```
**Assert** result contains `(["break"])`

---

### TC-AM-12: Long text truncated to 40 chars
**Input** function with a statement longer than 40 characters
**Assert** no single node label in the output exceeds 43 characters (40 + `"..."`)

---

### TC-AM-13: Double quotes in code replaced with single quotes
**Input** function with `printf("hello");`
**Assert** output does not contain `\"hello\"` inside a node label

---

### TC-AM-14: Counter resets between calls — no ID collision
**Input** call `generate()` twice on two different functions
**Assert** both results independently start node IDs from `N1`

---

### TC-AM-15: Nested if inside for
**Input**
```c
void nested(int n) {
    for (int i = 0; i < n; i++) {
        if (i % 2 == 0) {
            i++;
        }
    }
}
```
**Assert**
- Contains at least two distinct diamond nodes
- Syntactically valid Mermaid (passes `mermaid_validator.validate`)

---

## 3. `mermaid_validator.py` — `validate(mermaid)`

Returns `(bool, str)` — `(True, "")` on success, `(False, reason)` on failure.

### TC-MV-01: Valid minimal diagram
**Input** `"flowchart TD\n    N1 --> N2"`
**Expected** `(True, "")`

---

### TC-MV-02: Valid with labels and shapes
**Input**
```
flowchart TD
    N1(["start"]) --> N2{"x > 0"}
    N2 -->|Yes| N3["do thing"]
    N2 -->|No| N4([End])
    N3 --> N4
```
**Expected** `(True, "")`

---

### TC-MV-03: All valid directions
**Input** `"flowchart LR\n    A --> B"`, `"flowchart BT\n    A --> B"`, etc.
**Expected** `(True, "")` for TD, LR, BT, RL, TB

---

### TC-MV-04: Empty string
**Input** `""`
**Expected** `(False, ...)` — reason mentions missing header

---

### TC-MV-05: Missing flowchart header
**Input** `"graph TD\n    A --> B"`
**Expected** `(False, ...)` — `graph` is not accepted, only `flowchart`

---

### TC-MV-06: Invalid direction
**Input** `"flowchart XX\n    N1 --> N2"`
**Expected** `(False, ...)`

---

### TC-MV-07: Header only, no content
**Input** `"flowchart TD"`
**Expected** `(False, ...)` — reason mentions no content

---

### TC-MV-08: Unclosed string literal
**Input** `'flowchart TD\n    N1["unclosed --> N2'`
**Expected** `(False, ...)` — reason mentions unclosed string

---

### TC-MV-09: No edge definitions
**Input** `'flowchart TD\n    N1["only a node"]'`
**Expected** `(False, ...)` — reason mentions no edge definitions

---

### TC-MV-10: Unbalanced square brackets
**Input** `'flowchart TD\n    N1["text] --> N2'`
**Expected** `(False, ...)`

---

### TC-MV-11: Unbalanced parentheses
**Input** `'flowchart TD\n    N1("text --> N2\n    N2 --> N3'`
**Expected** `(False, ...)`

---

### TC-MV-12: Comments (lines starting with `%%`) ignored
**Input**
```
flowchart TD
    %% this is a comment
    N1 --> N2
```
**Expected** `(True, "")` — comment lines do not break validation

---

## 4. `mermaid_validator.py` — `validate_and_fix(mermaid, fn_code, max_retries=2)`

These require mocking `llm_client.fix`.

### TC-MVF-01: Already valid → no LLM call
**Input** valid Mermaid string
**Assert** `llm_client.fix` never called, original string returned unchanged

---

### TC-MVF-02: Invalid → LLM fix on first retry produces valid output
**Setup** mock `llm_client.fix` to return valid Mermaid on first call
**Assert** returns the fixed string, `llm_client.fix` called exactly once

---

### TC-MVF-03: Invalid → first retry still invalid → second retry valid
**Setup** mock returns invalid then valid
**Assert** `llm_client.fix` called twice, valid string returned

---

### TC-MVF-04: Invalid → both retries fail → best-effort returned
**Setup** mock always returns invalid Mermaid
**Assert** `llm_client.fix` called exactly `max_retries` times, last result returned

---

## 5. `models.py` — `JobStore`

### TC-JS-01: create_job returns Job with correct defaults
**Assert**
- `job.status == JobStatus.PENDING`
- `job.total_functions == 0`
- `job.processed_functions == 0`
- `job.results == []`
- `job.error_message is None`
- `job.code == <input code>`
- `job.job_id` is a non-empty string

---

### TC-JS-02: Two create_job calls → unique job IDs
**Assert** `job1.job_id != job2.job_id`

---

### TC-JS-03: get_job returns the created job
**Assert** `job_store.get_job(job.job_id) is job`

---

### TC-JS-04: get_job with unknown ID returns None
**Assert** `job_store.get_job("nonexistent") is None`

---

### TC-JS-05: results field accepts FunctionResult instances only (type check)
**Assert** appending `FunctionResult(name="f", code="...", mermaid="...")` succeeds,
appending a plain dict raises `TypeError` (if runtime type enforcement is added later)

---

### TC-JS-06: Concurrent creates do not produce duplicate IDs
**Setup** 50 threads each call `create_job("code")` simultaneously
**Assert** all 50 job IDs are unique

---

## 6. `ws_manager.py`

These require `pytest-asyncio`.

### TC-WS-01: connect accepts WebSocket and registers it
**Setup** mock WebSocket, call `await ws_manager.connect(job_id, ws)`
**Assert** `ws.accept()` called, connection stored internally

---

### TC-WS-02: broadcast sends JSON to all connections for job_id
**Setup** two mock WebSockets connected to the same `job_id`
**Assert** both receive the broadcast data via `send_json`

---

### TC-WS-03: broadcast does not send to connections for a different job_id
**Setup** ws1 connected to `job_id_A`, ws2 connected to `job_id_B`
**Assert** broadcasting to `job_id_A` only calls `ws1.send_json`

---

### TC-WS-04: broadcast handles closed WebSocket gracefully
**Setup** mock `send_json` to raise an exception
**Assert** no exception propagates, other connections still receive the message

---

### TC-WS-05: disconnect removes connection
**Setup** connect then disconnect
**Assert** subsequent broadcast sends nothing

---

## 7. REST API — `POST /api/jobs`

Use FastAPI `TestClient`.

### TC-API-01: Valid code → 201 with job_id and status
**Request** `POST /api/jobs` `{"code": "int f(void){return 0;}"}`
**Assert** status 201, body has `job_id` (non-empty string), `status == "pending"`

---

### TC-API-02: Missing code field → 422
**Request** `POST /api/jobs` `{}`
**Assert** status 422

---

### TC-API-03: Job is enqueued after creation
**Assert** `job_store.get_job(job_id).status` transitions away from `PENDING` once worker runs

---

## 8. REST API — `GET /api/jobs`

### TC-API-04: No jobs → empty list
**Assert** status 200, body `== []`

---

### TC-API-05: Returns all created jobs
**Setup** create 3 jobs
**Assert** status 200, len(body) == 3

---

### TC-API-06: Response shape — no `code` field
**Assert** none of the returned job objects contain a `code` key

---

### TC-API-07: Response shape — required fields present
**Assert** each job object has: `job_id`, `status`, `total_functions`, `processed_functions`, `results`, `error_message`

---

## 9. REST API — `GET /api/jobs/{job_id}`

### TC-API-08: Existing job → 200 with full detail
**Assert** status 200, body contains `code` field with original submitted code

---

### TC-API-09: Non-existent job_id → 404
**Request** `GET /api/jobs/does-not-exist`
**Assert** status 404

---

### TC-API-10: Completed job — results populated
**Setup** wait for worker to finish processing a 2-function C file
**Assert** `len(results) == 2`, each result has `name` and `mermaid`

---

### TC-API-11: Each result's mermaid starts with `flowchart TD`
**Assert** `result["mermaid"].startswith("flowchart TD")` for all results

---

## 10. Worker pipeline — `_process_job`

Mock `ast_analyzer`, `llm_client`/`ast_mermaid`, and `mermaid_validator`.

### TC-WK-01: Status transitions PENDING → RUNNING → COMPLETED
**Assert** job status is `RUNNING` during processing, `COMPLETED` after

---

### TC-WK-02: total_functions set after ast_analyzer call
**Setup** mock `find_functions` to return 3 functions
**Assert** `job.total_functions == 3` after step 1

---

### TC-WK-03: processed_functions increments after each function
**Assert** after each loop iteration, `processed_functions` increments by 1

---

### TC-WK-04: results contains FunctionResult instances
**Assert** `isinstance(job.results[i], FunctionResult)` for all i

---

### TC-WK-05: Exception during processing → status FAILED, error_message set
**Setup** mock `find_functions` to raise `RuntimeError("parse error")`
**Assert** `job.status == JobStatus.FAILED`, `job.error_message == "parse error"`

---

### TC-WK-06: Broadcasts fired in correct order
**Assert** broadcast messages received in order: `start` → N×`progress` → `complete`

---

### TC-WK-07: DIAGRAM_MODE=ast uses ast_mermaid.generate
**Setup** `os.environ["DIAGRAM_MODE"] = "ast"`
**Assert** `ast_mermaid.generate` called, `llm_client.generate` not called

---

### TC-WK-08: DIAGRAM_MODE=llm uses llm_client.generate
**Setup** `os.environ["DIAGRAM_MODE"] = "llm"`
**Assert** `llm_client.generate` called, `ast_mermaid.generate` not called

---

## 11. Integration tests

End-to-end via `TestClient` with real `ast_analyzer` and `ast_mermaid` (no mocks).

### TC-INT-01: Full pipeline with 2-function C file
**Input**
```c
int add(int a, int b) { return a + b; }
int mul(int a, int b) { return a * b; }
```
**Steps**
1. `POST /api/jobs` → get `job_id`
2. Poll `GET /api/jobs/{job_id}` until status is `completed`
**Assert**
- `total_functions == 2`
- `processed_functions == 2`
- `len(results) == 2`
- `results[0]["name"] == "add"`, `results[1]["name"] == "mul"`
- Both `mermaid` values start with `flowchart TD`

---

### TC-INT-02: C code with no functions → job completes with 0 results
**Input** `"struct Foo { int x; };"`
**Assert** `total_functions == 0`, `results == []`, `status == "completed"`

---

### TC-INT-03: Job appears in GET /api/jobs list
**Steps**
1. `POST /api/jobs` → `job_id`
2. `GET /api/jobs`
**Assert** `job_id` is present in the returned list

---

### TC-INT-04: ast_mermaid output passes mermaid_validator for simple functions
**Input** any single-function C file processed with `DIAGRAM_MODE=ast`
**Assert** `mermaid_validator.validate(result["mermaid"])[0] == True`

---

### TC-INT-05: Concurrent job submissions
**Setup** submit 5 jobs simultaneously from 5 threads
**Assert** all 5 jobs eventually reach `completed` or `failed` (none stuck in `running`)
