from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
import threading, uuid

class JobStatus(Enum):
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELED = 'canceled'

@dataclass
class FunctionResult:
    name: str
    code: str
    mermaid: str

@dataclass
class Job:
    job_id: str
    code: str
    model: str | None = None
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    total_functions: int = 0
    processed_functions: int = 0
    results: list[FunctionResult] = field(default_factory=list)
    error_message: str | None = None

class JobStore:
    def __init__(self):
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def create_job(self, code: str, model: str | None = None) -> Job:
        job_id = str(uuid.uuid4())
        job = Job(job_id=job_id, code=code, model=model)
        with self._lock:
            self._jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update_job(self, job: Job):
        with self._lock:
            self._jobs[job.job_id] = job
    
    def all_jobs(self) -> list[Job]:
        with self._lock:
            return list(self._jobs.values())

job_store = JobStore()