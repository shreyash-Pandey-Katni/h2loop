from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from pydantic import BaseModel
from app.models import job_store, JobStatus
from app.ws_manager import ws_manager
from app import worker, llm_client, mermaid_validator

router = APIRouter()

class CreateJobRequest(BaseModel):
    code: str
    model: str | None = None

def _serialize(job, include_code:bool) -> dict:
    data = {
        "job_id": job.job_id,
        "status": job.status,
        "model": job.model,
        "created_at": job.created_at.isoformat(),
        "total_functions": job.total_functions,
        "processed_functions": job.processed_functions,
        "results": [{"name": result.name, "mermaid": result.mermaid} for result in job.results],
        "error": job.error_message,
    }
    if include_code:
        data["code"] = job.code
    return data

@router.post("/api/jobs", status_code=201)
def create_job(req: CreateJobRequest):
    job = job_store.create_job(req.code, model=req.model)
    worker.enqueue(job.job_id)
    return {"job_id": job.job_id, "status": job.status}

@router.get("/api/jobs")
def list_jobs():
    return [_serialize(job, include_code=False) for job in job_store.all_jobs()]

@router.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize(job, include_code=True)

@router.post("/api/jobs/{job_id}/functions/{func_index}/fix")
def fix_function(job_id: str, func_index: int):
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in (JobStatus.COMPLETED, JobStatus.FAILED):
        raise HTTPException(status_code=409, detail="Job is still processing")
    with job_store._lock:
        if func_index < 0 or func_index >= len(job.results):
            raise HTTPException(status_code=404, detail="Function index out of range")
        fn_result = job.results[func_index]

    new_mermaid = llm_client.generate(fn_result.code, model=job.model)
    new_mermaid = mermaid_validator.validate_and_fix(new_mermaid, fn_result.code, model=job.model)

    with job_store._lock:
        job.results[func_index].mermaid = new_mermaid

    return {"name": fn_result.name, "mermaid": new_mermaid}


@router.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    await ws_manager.connect(job_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # Keep connection alive
    except WebSocketDisconnect:
        ws_manager.disconnect(job_id, websocket)
