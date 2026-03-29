import queue, threading, os, asyncio
from app.models import job_store, JobStatus, FunctionResult
from app.ws_manager import ws_manager
from app import ast_analyzer, llm_client, ast_mermaid, mermaid_validator, context

_queue: queue.Queue = queue.Queue()
DIAGRAM_MODE = os.getenv("DIAGRAM_MODE", "ast")  # "ast" or "llm"

print(f"Worker started with DIAGRAM_MODE={DIAGRAM_MODE}")
def enqueue(job_id: str):
    _queue.put(job_id)

def start():
    t = threading.Thread(target=_loop, daemon=True)
    t.start()

def _loop():
    while True:
        job_id = _queue.get()
        _process_job(job_id)

def _broadcast(job_id: str, data: dict):
    loop = context.get_loop()
    if loop:
        asyncio.run_coroutine_threadsafe(ws_manager.broadcast(job_id, data), loop)

def _process_job(job_id: str):
    job = job_store.get_job(job_id=job_id)
    try:
        with job_store._lock:
            job.status = JobStatus.RUNNING
        functions = ast_analyzer.find_functions(job.code)
        with job_store._lock:
            job.total_functions = len(functions)
        _broadcast(job_id, {"type": "start", "total": len(functions)})

        for fn in functions:
            if DIAGRAM_MODE == "ast":
                mermaid = ast_mermaid.generate(fn)
            else:
                mermaid = llm_client.generate(fn["code"], model=job.model)
                mermaid = mermaid_validator.validate_and_fix(mermaid, fn["code"], model=job.model)

            with job_store._lock:
                job.results.append(FunctionResult(
                    name=fn["name"],
                    code=fn["code"],
                    mermaid=mermaid,
                ))
                job.processed_functions += 1
            _broadcast(job_id, {
                "type": "progress",
                "processed": job.processed_functions,
                "total": job.total_functions,
                "latest": {"name": fn["name"], "mermaid": mermaid},
            })

        with job_store._lock:
            job.status = JobStatus.COMPLETED
        _broadcast(job_id, {"type": "complete"})

    except Exception as e:
        with job_store._lock:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
        try:
            _broadcast(job_id, {"type": "error", "error": str(e)})
        except Exception:
            pass