import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from app.models import JobStatus
from app.ws_manager import ws_manager
from app import worker, llm_client, mermaid_validator, database

logger = logging.getLogger("app.routes")
router = APIRouter()

MAX_CODE_LENGTH = 100_000  # 100 KB

class CreateJobRequest(BaseModel):
    code: str = Field(..., max_length=MAX_CODE_LENGTH)
    model: str | None = None
    diagram_mode: Literal["ast", "llm"] | None = None

@router.get("/api/health")
async def health():
    return {"status": "ok"}

def _serialize(job, include_code:bool) -> dict:
    data = {
        "job_id": job.job_id,
        "status": job.status.value if isinstance(job.status, JobStatus) else job.status,
        "model": job.model,
        "diagram_mode": job.diagram_mode,
        "created_at": job.created_at.isoformat(),
        "total_functions": job.total_functions,
        "processed_functions": job.processed_functions,
        "results": [{"name": result.name, "mermaid": result.mermaid, "code": result.code} for result in job.results],
        "error": job.error_message,
    }
    if include_code:
        data["code"] = job.code
    return data

@router.post("/api/jobs", status_code=201)
async def create_job(req: CreateJobRequest):
    job = await database.create_job(req.code, model=req.model, diagram_mode=req.diagram_mode)
    logger.info("Created job %s (model=%s, diagram_mode=%s)", job.job_id, req.model, req.diagram_mode)
    worker.enqueue(job.job_id)
    return {"job_id": job.job_id, "status": job.status.value if isinstance(job.status, JobStatus) else job.status}

@router.get("/api/jobs")
async def list_jobs():
    jobs = await database.all_jobs()
    return [_serialize(job, include_code=False) for job in jobs]

@router.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    job = await database.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize(job, include_code=True)

@router.post("/api/jobs/{job_id}/functions/{func_index}/fix")
async def fix_function(job_id: str, func_index: int):
    job = await database.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in (JobStatus.COMPLETED, JobStatus.FAILED):
        raise HTTPException(status_code=409, detail="Job is still processing")
    if func_index < 0 or func_index >= len(job.results):
        raise HTTPException(status_code=404, detail="Function index out of range")
    fn_result = job.results[func_index]

    logger.info("Fix requested for job %s function %d", job_id, func_index)
    new_mermaid = llm_client.generate(fn_result.code, model=job.model)
    new_mermaid = mermaid_validator.validate_and_fix(new_mermaid, fn_result.code, model=job.model)

    await database.update_function_mermaid(job_id, func_index, new_mermaid)

    return {"name": fn_result.name, "mermaid": new_mermaid}


@router.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    await ws_manager.connect(job_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # Keep connection alive
    except WebSocketDisconnect:
        ws_manager.disconnect(job_id, websocket)
