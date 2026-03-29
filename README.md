# H2Loop

H2Loop converts C source code into interactive Mermaid flowcharts. Paste your code, pick a model, and get a diagram for every function — rendered in a Figma-like canvas with zoom, pan, and SVG/PNG export.

## Architecture

```
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│   Frontend   │──────▶│   Backend    │──────▶│   Ollama /   │
│  React + TS  │  API  │   FastAPI    │ LLM   │  Cloud LLM   │
│  Nginx :80   │◀──WS──│  Uvicorn     │       │              │
└──────────────┘       └──────────────┘       └──────────────┘
     :3000                 :8001
```

- **Frontend** — React 19, TypeScript, Tailwind CSS 4, Mermaid 11, Vite 8. Served by Nginx which also proxies `/api/` and `/ws/` to the backend.
- **Backend** — FastAPI, Python 3.11. Uses `ast-grep-py` for C function extraction, `litellm` for multi-provider LLM calls, `aiosqlite` for persistence.
- **LLM** — Default: Ollama (local, free). Also supports GitHub Models, OpenAI, Anthropic, and any provider supported by [litellm](https://github.com/BerriAI/litellm).

## Diagram Modes

| Mode | `DIAGRAM_MODE` | How it works |
|------|----------------|-------------|
| **AST** | `ast` | Parses C code with ast-grep and generates Mermaid from the AST directly. Fast, deterministic, no LLM needed. |
| **LLM** | `llm` | Sends each function to an LLM with few-shot prompt engineering. Richer diagrams, requires an LLM backend. |

---

## Quick Start (Docker)

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and [Docker Compose](https://docs.docker.com/compose/install/) v2+
- ~4 GB RAM free (for Ollama + model)

### 1. Clone and configure

```bash
git clone https://github.com/shreyash-Pandey-Katni/h2loop.git
cd h2loop
```

Create a `.env` file (or edit the existing one):

```env
# "ast" for pure AST mode (no LLM), "llm" for LLM-generated diagrams
DIAGRAM_MODE=ast

# Default model (used when user doesn't pick one in the UI)
LLM_MODEL=ollama/granite4

# Comma-separated allowed origins for CORS
CORS_ORIGINS=http://localhost:3000
```

### 2. Start everything

```bash
docker compose up -d
```

This starts 4 services:
1. **ollama** — Local LLM server
2. **ollama-pull** — Downloads the `granite4` model (runs once, then exits)
3. **backend** — FastAPI on port 8001
4. **frontend** — Nginx + SPA on port 3000

Wait until all services are healthy:

```bash
docker compose ps
```

### 3. Open the app

Go to **http://localhost:3000**

Paste C code in the sidebar, pick a model, and click **Analyze**.

---

## Using Different LLMs

H2Loop uses [litellm](https://docs.litellm.ai/) under the hood, so it can talk to virtually any LLM provider. The model string format is `provider/model-name`.

### Option 1: Ollama (Local, Free)

This is the default. Ollama runs inside Docker alongside the app.

```env
DIAGRAM_MODE=llm
LLM_MODEL=ollama/granite4
```

To use a different Ollama model, change the model name and the pull command in `docker-compose.yml`:

```yaml
# In the ollama-pull service:
entrypoint: ["ollama", "pull", "qwen2.5-coder:7b"]
```

```env
LLM_MODEL=ollama/qwen2.5-coder:7b
```

Good local models for code tasks: `granite4`, `qwen2.5-coder:7b`, `codellama:7b`, `deepseek-coder-v2:16b`.

### Option 2: GitHub Models (Free Tier Available)

Use models hosted on [GitHub Models](https://github.com/marketplace/models) via your GitHub token.

1. Create a [GitHub Personal Access Token](https://github.com/settings/tokens) (classic, no special scopes needed).

2. Add to `.env`:

```env
DIAGRAM_MODE=llm
LLM_MODEL=github/gpt-4o-mini
GITHUB_TOKEN=ghp_your_token_here
```

3. Pass the token to the backend container. Add to `docker-compose.yml` under `backend.environment`:

```yaml
backend:
  environment:
    LLM_API_BASE: http://ollama:11434
    GITHUB_TOKEN: ${GITHUB_TOKEN}
```

4. Rebuild:

```bash
docker compose up -d --build backend
```

Available GitHub Models: `gpt-4o-mini`, `gpt-4o`, `Phi-4`, `Mistral-Large`, etc. Check [GitHub Marketplace](https://github.com/marketplace/models) for the full list.

### Option 3: OpenAI / Anthropic / Any litellm Provider

Since the backend uses litellm, you can use any supported provider by setting the right `LLM_MODEL` and API key.

**OpenAI:**

```env
DIAGRAM_MODE=llm
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
```

```yaml
# docker-compose.yml → backend.environment
OPENAI_API_KEY: ${OPENAI_API_KEY}
```

**Anthropic:**

```env
DIAGRAM_MODE=llm
LLM_MODEL=anthropic/claude-sonnet-4-20250514
ANTHROPIC_API_KEY=sk-ant-...
```

```yaml
# docker-compose.yml → backend.environment
ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
```

**Google Gemini:**

```env
DIAGRAM_MODE=llm
LLM_MODEL=gemini/gemini-2.0-flash
GEMINI_API_KEY=...
```

See the full [litellm provider list](https://docs.litellm.ai/docs/providers) for all options.

### Option 4: AST Only (No LLM Required)

If you don't want to use any LLM at all:

```env
DIAGRAM_MODE=ast
```

This uses ast-grep to parse C code and generates Mermaid directly from the syntax tree. No API keys, no model downloads, instant results.

---

## Local Development (Without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# For running tests:
pip install -r requirements-dev.txt

# Set env vars
export DIAGRAM_MODE=ast
export LLM_MODEL=ollama/granite4
export LLM_API_BASE=http://localhost:11434
export CORS_ORIGINS=http://localhost:5173

uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Opens at **http://localhost:5173** with hot-reload. The Vite dev server proxies `/api/` and `/ws/` to `http://localhost:8000`.

### Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check → `{"status": "ok"}` |
| `POST` | `/api/jobs` | Create analysis job. Body: `{"code": "...", "model": "ollama/granite4"}` |
| `GET` | `/api/jobs` | List all jobs |
| `GET` | `/api/jobs/{id}` | Get job detail with results |
| `POST` | `/api/jobs/{id}/functions/{idx}/fix` | Re-generate diagram for one function |
| `WS` | `/ws/{id}` | Real-time progress (token streaming, progress, complete/error) |

The `code` field is capped at **100,000 characters**.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DIAGRAM_MODE` | `llm` | `ast` or `llm` |
| `LLM_MODEL` | `ollama/qwen2.5-coder:7b` | Default model string |
| `LLM_API_BASE` | `http://localhost:11434` | Ollama API base URL |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins |
| `GITHUB_TOKEN` | — | For GitHub Models provider |
| `OPENAI_API_KEY` | — | For OpenAI provider |
| `ANTHROPIC_API_KEY` | — | For Anthropic provider |
| `GEMINI_API_KEY` | — | For Google Gemini provider |

---

## Project Structure

```
h2loop/
├── docker-compose.yml      # Orchestrates all services
├── .env                    # Environment config
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt    # Production deps
│   ├── requirements-dev.txt # Test deps (pytest)
│   └── app/
│       ├── main.py         # FastAPI app + CORS + lifespan
│       ├── routes.py       # API endpoints + WebSocket
│       ├── database.py     # Async SQLite persistence
│       ├── worker.py       # Background job processor
│       ├── ws_manager.py   # WebSocket broadcast manager
│       ├── llm_client.py   # Multi-provider LLM integration
│       ├── ast_analyzer.py # C function extraction via ast-grep
│       ├── ast_mermaid.py  # AST → Mermaid converter
│       ├── mermaid_validator.py # Syntax validation + auto-fix
│       ├── code_signals.py # Structural signal extraction
│       ├── models.py       # Data models (Job, FunctionResult)
│       └── context.py      # Event loop context for worker
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf          # Reverse proxy config
│   ├── package.json
│   └── src/
│       ├── App.tsx         # Router + layout
│       ├── components/     # AppShell, Sidebar, CanvasView, MermaidDiagram
│       ├── context/        # JobContext (state + WebSocket)
│       ├── hooks/          # useJobWebSocket
│       ├── api/            # HTTP client
│       ├── utils/          # SVG/PNG export
│       └── types.ts        # TypeScript types
```

---

## License

MIT
