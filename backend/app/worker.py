import queue, threading, os, asyncio
from app.models import JobStatus, FunctionResult
from app.ws_manager import ws_manager
from app import ast_analyzer, llm_client, ast_mermaid, mermaid_validator, context, database, code_signals

_queue: queue.Queue = queue.Queue()
DIAGRAM_MODE = os.getenv("DIAGRAM_MODE", "llm")  # "ast" or "llm"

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

def _db(coro):
    """Run an async database coroutine from the worker thread."""
    return asyncio.run_coroutine_threadsafe(coro, context.get_loop()).result(timeout=30)

def _broadcast(job_id: str, data: dict):
    loop = context.get_loop()
    if loop:
        asyncio.run_coroutine_threadsafe(ws_manager.broadcast(job_id, data), loop)

def _process_job(job_id: str):
    job = _db(database.get_job(job_id))
    try:
        _db(database.update_job_status(job_id, JobStatus.RUNNING))
        functions = ast_analyzer.find_functions(job.code)
        _db(database.update_job_counts(job_id, total_functions=len(functions)))
        _broadcast(job_id, {"type": "start", "total": len(functions)})

        for idx, fn in enumerate(functions):
            if DIAGRAM_MODE == "ast":
                mermaid = ast_mermaid.generate(fn)
            else:
                # Extract structural signals and stream tokens
                sig = code_signals.extract(fn["code"])
                sig_text = code_signals.format_for_prompt(sig)
                accumulated = ""
                for token, accumulated in llm_client.generate_stream(fn["code"], model=job.model, signals_text=sig_text):
                    _broadcast(job_id, {
                        "type": "token",
                        "content": token,
                        "func_index": idx,
                    })
                mermaid = llm_client._clean_response(accumulated)
                mermaid = mermaid_validator.validate_and_fix(mermaid, fn["code"], model=job.model)

            _db(database.add_function_result(job_id, idx, fn["name"], fn["code"], mermaid))
            _db(database.update_job_counts(job_id, processed_functions=idx + 1))
            _broadcast(job_id, {
                "type": "progress",
                "processed": idx + 1,
                "total": len(functions),
                "latest": {"name": fn["name"], "mermaid": mermaid},
            })

        _db(database.update_job_status(job_id, JobStatus.COMPLETED))
        _broadcast(job_id, {"type": "complete"})

    except Exception as e:
        _db(database.update_job_status(job_id, JobStatus.FAILED, error_message=str(e)))
        try:
            _broadcast(job_id, {"type": "error", "error": "Analysis failed. Check job details for more info."})
        except Exception:
            pass