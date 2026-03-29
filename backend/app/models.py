from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timezone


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
    diagram_mode: str | None = None
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    total_functions: int = 0
    processed_functions: int = 0
    results: list[FunctionResult] = field(default_factory=list)
    error_message: str | None = None