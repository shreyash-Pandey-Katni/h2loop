# Architectural Decision Records

All significant design choices made for the C Code Analyzer project, along with their rationale and trade-offs.

---

## ADR-001: FastAPI over Flask

**Decision**: Use FastAPI as the Python web framework.

**Reasoning**:
- Native `async`/`await` support — required for WebSocket endpoints without extra libraries.
- Built-in WebSocket support via `@router.websocket()`.
- Automatic request/response validation via Pydantic.
- Auto-generated OpenAPI docs at `/docs` for free.

**Trade-off**: Slightly steeper learning curve than Flask, but the async and typing benefits outweigh this.

---

## ADR-002: SQLite with WAL mode over in-memory store

**Decision**: Use async SQLite (`aiosqlite`) with WAL journal mode for persistent job and function-result storage, replacing the original in-memory `dict` + `threading.Lock`.

**Reasoning**:
- Jobs and results survive backend restarts — critical for any non-trivial deployment.
- WAL (Write-Ahead Logging) mode allows concurrent reads while a write is in progress, avoiding lock contention between the API reader and the worker writer.
- SQLite requires zero operational overhead — no separate database service, no TCP connection, no credentials.
- The database file lives in a Docker volume (`backend_data:/app/data`), so data persists across container recreations.
- `aiosqlite` provides an async interface that integrates cleanly with FastAPI's event loop.

**Trade-off**: Single-writer limitation of SQLite. Acceptable for the current single-worker architecture; a move to PostgreSQL would be needed for multi-process writes.

---

## ADR-003: Single background daemon thread (known limitation)

**Decision**: Use a single `threading.Thread` reading from `queue.Queue` to process jobs sequentially.

**Reasoning**:
- Simplest correct implementation — no race conditions on shared job state.
- No external task queue (Celery, Redis) needed.
- Sufficient for the assignment's single-user demonstration scope.

**Known limitation**: Jobs are processed one at a time. Concurrent submissions queue up.

**Next iteration**: Replace with `concurrent.futures.ThreadPoolExecutor(max_workers=N)` to process multiple jobs in parallel.

---

## ADR-004: LiteLLM over raw HTTP client

**Decision**: Use `litellm.completion()` instead of manually constructing HTTP requests with `httpx`.

**Reasoning**:
- Provider-agnostic interface — switching from Ollama to OpenAI, Anthropic, or Gemini requires only a `.env` change (`LLM_MODEL=gpt-4o`), zero code changes.
- Handles auth headers, request shaping, and response parsing for all providers.
- Reduces boilerplate: no manual JSON construction or response parsing.
- Ollama is supported natively via the `ollama/` model prefix.

**Trade-off**: Adds a dependency (`litellm`), but the flexibility gain is worth it.

---

## ADR-005: Granite 4 via Ollama as default LLM

**Decision**: Default `LLM_MODEL=ollama/granite4` running locally via the `ollama/ollama` Docker image.

**Reasoning**:
- No API key required — works out of the box after `docker-compose up`.
- IBM Granite 4 has strong code understanding capabilities suitable for Mermaid generation.
- Runs entirely locally — no external network dependency or cost per call.

**Trade-off**: Requires downloading the model. Slower than hosted APIs on CPU. Can be swapped via `.env` for any LiteLLM-supported provider.

---

## ADR-006: Client-side Mermaid rendering (no image generation)

**Decision**: Render Mermaid diagrams interactively in the browser using `mermaid.js`, not as static images generated on the backend.

**Reasoning**:
- The assignment asks for an interactive, dynamic format like `mermaid.live` — not PNGs.
- `mermaid.js` renders SVG directly into the DOM, making diagrams pannable, zoomable, and selectable.
- Eliminates the need for any rendering infrastructure on the backend (no Puppeteer, no Chromium, no headless browser).
- Backend only needs to store and transmit the raw Mermaid syntax string.

---

## ADR-007: Pure Python Mermaid syntax validation

**Decision**: Validate generated Mermaid syntax using regex/structural checks in Python, with no Node.js in the backend.

**Reasoning**:
- The only reason to use Node.js (`@mermaid-js/parser`) would be for syntax validation. Since rendering is entirely client-side, there is no other Node.js requirement.
- Adding Node.js to the backend Docker image doubles its complexity and size for a single use case.
- The Python validator catches the most common LLM mistakes: missing header, empty output, unclosed quotes, missing edges, unbalanced brackets.
- `mermaid.js` in the frontend acts as the final authoritative validator — if a diagram slips through and fails to render, the `MermaidDiagram` component shows a graceful error state.

**Trade-off**: The Python validator is not as thorough as the official Mermaid parser. This is acceptable because the LLM retry loop (up to 2 retries) handles edge cases, and frontend rendering is the safety net.

---

## ADR-008: context.py to break circular import

**Decision**: Introduce a dedicated `context.py` module to hold the asyncio event loop singleton, rather than storing it in `main.py`.

**Reasoning**:
- `worker.py` needs the running event loop to call `asyncio.run_coroutine_threadsafe()` for WebSocket broadcasting.
- If `worker.py` imported `main.py` directly, and `main.py` imported `worker.py`, a circular import would result.
- `context.py` is a neutral module with no imports from the rest of the app. Both `main.py` (sets the loop) and `worker.py` (reads the loop) can import it safely.

---

## ADR-009: WebSockets over polling for real-time progress

**Decision**: Use WebSockets (`/ws/{job_id}`) to push job progress from the backend to the frontend instead of having the frontend poll `GET /api/jobs/{job_id}` on an interval.

**Reasoning**:
- Eliminates unnecessary HTTP requests when nothing has changed.
- Progress updates appear immediately as each function is processed, not on the next poll interval.
- FastAPI has first-class WebSocket support — no extra library needed.
- `asyncio.run_coroutine_threadsafe` bridges the worker thread to the async WebSocket broadcast cleanly.

**Trade-off**: Slightly more complex than polling. WebSocket connections require the nginx proxy to pass `Upgrade` headers. Handled in `nginx.conf`.

---

## ADR-010: DIAGRAM_MODE env var for dual generation paths

**Decision**: Support two diagram generation strategies — `DIAGRAM_MODE=llm` (LiteLLM) and `DIAGRAM_MODE=ast` (manual AST traversal) — switchable via environment variable.

**Reasoning**:
- The assignment asks for both approaches as bonus tasks.
- An env var switch means both implementations ship in the same codebase without branching or feature flags in business logic.
- The worker reads `DIAGRAM_MODE` once at startup and routes to the correct generator.

---

## ADR-011: Manual AST traversal for flowchart generation (bonus)

**Decision**: Implement `ast_mermaid.py` to generate Mermaid diagrams by walking the C AST via `ast-grep-py` instead of calling an LLM.

**Reasoning**:
- Demonstrates deep understanding of code structure without relying on LLM output.
- Deterministic — same input always produces the same diagram.
- Focused on high-level control flow only: `if`/`else`, `for`/`while`/`do-while`, `return`, function calls.
- `ast-grep-py` provides `.children()` and node kind inspection for tree traversal in pure Python.

**Trade-off**: More complex to implement correctly than LLM generation, especially for nested control flow. Edge cases (e.g., deeply nested `if` chains, `break`/`continue`) are handled as generic process nodes.

---

## ADR-012: Multi-stage Docker build for frontend

**Decision**: Use a two-stage Dockerfile for the frontend: `node:20-alpine` to build, `nginx:alpine` to serve.

**Reasoning**:
- The final production image only contains compiled static files and nginx — no Node.js, no `node_modules`.
- Significantly smaller image size vs. serving with `node` directly.
- nginx serves static files efficiently and proxies `/api` and `/ws` to the backend, eliminating CORS issues entirely.

---

## ADR-013: ollama-pull init container in docker-compose

**Decision**: Add an `ollama-pull` one-shot service in `docker-compose.yml` that pulls `qwen2.5` before the backend starts.

**Reasoning**:
- Without this, the first `docker-compose up` would start the backend before the model is available, causing LLM calls to fail silently.
- An init container is the standard Docker Compose pattern for one-time setup tasks.
- The backend service uses `depends_on: ollama-pull: condition: service_completed_successfully` to guarantee model availability.

**Trade-off**: First `docker-compose up` takes longer due to the model download (~4-5 GB). Subsequent startups reuse the `ollama_data` volume and are fast.

---

## ADR-014: No structured logging in this iteration

**Decision**: Defer structured logging to the next iteration.

**Reasoning**:
- Keeping scope minimal for the first iteration.
- Python's `logging` module, `LOG_LEVEL` env var, and structured output (request IDs, job lifecycle events, LLM call durations, validation outcomes) will be added in the next iteration.

---

## ADR-016: Kafka deferred to next iteration (currently queue.Queue)

**Decision**: Use Python's built-in `queue.Queue` for job queuing in this iteration. Kafka will replace it in the next iteration.

**Current limitation**: `queue.Queue` is in-process only — jobs are lost if the backend restarts, and only one backend instance can consume jobs.

**Next iteration plan**:
- Backend publishes job IDs to a Kafka topic (`jobs`) on `POST /api/jobs` using `confluent-kafka` or `aiokafka`.
- A separate consumer group reads from the `jobs` topic and calls `_process_job`.
- Decouples job submission from processing — backend and worker can scale independently.
- Provides durable job queuing — jobs survive backend restarts (Kafka retains messages).
- Enables horizontal scaling — multiple worker instances can consume from the same topic.
- Requires: `confluent-kafka` (or `aiokafka`) in `requirements.txt`, a `kafka` + `zookeeper` service in `docker-compose.yml`.

**Why deferred**: Adds significant operational complexity (Kafka + Zookeeper services, topic management, consumer group offsets) that is unnecessary for the current single-instance scope.

---

## ADR-017: CORS origins from environment variable

**Decision**: Read allowed CORS origins from the `CORS_ORIGINS` environment variable (comma-separated), defaulting to `http://localhost:3000`.

**Reasoning**:
- Hardcoding `*` (allow-all) is a security risk — any site could make authenticated API calls.
- An env var makes it trivial to add production domains without code changes.
- The default value covers the local development workflow.

---

## ADR-018: Health endpoint with Docker healthcheck

**Decision**: Add `GET /api/health` returning `{"status": "ok"}`, and configure Docker Compose to probe it.

**Reasoning**:
- Docker Compose `healthcheck` marks the backend container as healthy/unhealthy, enabling `depends_on: condition: service_healthy` for dependent services.
- Provides a standard probe target for load balancers and monitoring in production.
- Zero-cost endpoint — no database query, just a JSON response.

---

## ADR-019: Input size cap at 100 KB

**Decision**: Limit the `code` field in `POST /api/jobs` to 100,000 characters via Pydantic `Field(max_length=100_000)`.

**Reasoning**:
- Prevents accidental or malicious submission of massive payloads that would stall the LLM or exhaust memory.
- 100 KB comfortably covers any reasonable C source file while blocking abuse.
- Pydantic validates at the request boundary — rejected before any processing begins.

---

## ADR-020: Separate production and dev requirements

**Decision**: Split Python dependencies into `requirements.txt` (production only) and `requirements-dev.txt` (adds pytest, pytest-asyncio).

**Reasoning**:
- The production Docker image installs only `requirements.txt`, keeping the image smaller and reducing the attack surface.
- `requirements-dev.txt` uses `-r requirements.txt` to inherit production deps, so local development gets everything.

---

## ADR-021: Batch query for function results (N+1 fix)

**Decision**: In `all_jobs()`, fetch all function results in a single `WHERE job_id IN (...)` query and group by job ID in Python, instead of issuing one query per job.

**Reasoning**:
- The original implementation executed N+1 queries (1 for jobs + 1 per job for results), which degrades linearly as job count grows.
- A single batch query reduces database round-trips to exactly 2 regardless of job count.
- Grouping in a Python `dict` is trivial and keeps the database layer simple.

---

## ADR-022: Sanitize error messages in WebSocket broadcasts

**Decision**: Broadcast a generic `"Analysis failed. Check job details for more info."` message over WebSocket when a job fails, while storing the raw exception in the database.

**Reasoning**:
- Raw `str(e)` can leak internal paths, stack traces, or LLM API error details to the client.
- The detailed error remains accessible via `GET /api/jobs/{id}` for debugging, but is not pushed proactively to all connected clients.
- Follows the principle of minimal information exposure at system boundaries.

---

## ADR-023: Split-pane layout (diagram + source code)

**Decision**: Display function results in a split-pane view — interactive Mermaid diagram on the left, original C source code and Mermaid syntax on the right — with a toggle button to collapse the right panel.

**Reasoning**:
- The assignment explicitly requires showing the original C code alongside the generated flowchart for comparison.
- A collapsible right panel lets users maximize the diagram when they don't need the source view.
- The backend now includes the function's `code` in the results serialization, making the C source available to the frontend without an extra API call.

---

## ADR-024: In-place state update over page reload

**Decision**: After "Fix with AI" regenerates a diagram, update the React state in-place via `updateFunctionResult()` in `JobContext` instead of calling `window.location.reload()`.

**Reasoning**:
- A full page reload discards all React state — sidebar scroll position, expanded sections, streaming tokens, panel open/close state.
- The fix API returns the new `{ name, mermaid }` directly, so we can patch the single affected result in the `currentJob.results` array without re-fetching.
- Standard React pattern: lift state updates into context so any consuming component re-renders automatically.

---

## ADR-025: `datetime.now(timezone.utc)` over `datetime.utcnow()`

**Decision**: Use `datetime.now(timezone.utc)` instead of the deprecated `datetime.utcnow()` for all timestamp generation.

**Reasoning**:
- `datetime.utcnow()` is deprecated since Python 3.12 — it returns a naive datetime with no timezone info, which is error-prone.
- `datetime.now(timezone.utc)` returns a timezone-aware datetime, eliminating ambiguity.
- Ensures forward compatibility with future Python versions that may remove `utcnow()`.

---

## ADR-015: Vite + React + TypeScript + Tailwind CSS

**Decision**: Scaffold the frontend with Vite, React, TypeScript, and Tailwind CSS.

**Reasoning**:
- **Vite**: significantly faster dev server and build times than Create React App.
- **TypeScript**: catches type mismatches between frontend and backend API responses at compile time.
- **Tailwind CSS**: utility-first classes keep styling co-located with components, no separate CSS files to manage.
- Vite's dev proxy (`/api`, `/ws`) means the frontend calls relative paths — no CORS configuration needed during development.
