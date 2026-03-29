"""Async SQLite persistence layer for jobs and function results."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import aiosqlite

from app.models import Job, JobStatus, FunctionResult

logger = logging.getLogger("app.database")

_db_path: str = "data/h2loop.db"
_db: aiosqlite.Connection | None = None


async def init_db(path: str = "data/h2loop.db") -> None:
    global _db_path, _db
    _db_path = path
    logger.info("Initializing database at %s", path)
    _db = await aiosqlite.connect(path)
    _db.row_factory = aiosqlite.Row
    await _db.execute("PRAGMA journal_mode=WAL")
    await _db.executescript(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            code TEXT NOT NULL,
            model TEXT,
            diagram_mode TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            total_functions INTEGER NOT NULL DEFAULT 0,
            processed_functions INTEGER NOT NULL DEFAULT 0,
            error_message TEXT
        );
        CREATE TABLE IF NOT EXISTS function_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL REFERENCES jobs(job_id),
            func_index INTEGER NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            mermaid TEXT NOT NULL
        );
        """
    )
    await _db.commit()
    # Migration: add diagram_mode column to existing databases
    try:
        await _db.execute("ALTER TABLE jobs ADD COLUMN diagram_mode TEXT")
        await _db.commit()
        logger.info("Migration: added diagram_mode column")
    except Exception:
        logger.debug("Migration skipped: diagram_mode column already exists")


async def close_db() -> None:
    global _db
    if _db:
        await _db.close()
        _db = None
        logger.info("Database connection closed")


def _conn() -> aiosqlite.Connection:
    assert _db is not None, "Database not initialised — call init_db() first"
    return _db


async def create_job(code: str, model: str | None = None, diagram_mode: str | None = None) -> Job:
    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    await _conn().execute(
        "INSERT INTO jobs (job_id, code, model, diagram_mode, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (job_id, code, model, diagram_mode, JobStatus.PENDING.value, now.isoformat()),
    )
    await _conn().commit()
    return Job(job_id=job_id, code=code, model=model, diagram_mode=diagram_mode, created_at=now)


async def get_job(job_id: str) -> Job | None:
    cursor = await _conn().execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    job = Job(
        job_id=row["job_id"],
        code=row["code"],
        model=row["model"],
        diagram_mode=row["diagram_mode"],
        status=JobStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        total_functions=row["total_functions"],
        processed_functions=row["processed_functions"],
        error_message=row["error_message"],
    )
    cursor2 = await _conn().execute(
        "SELECT * FROM function_results WHERE job_id = ? ORDER BY func_index",
        (job_id,),
    )
    for fr_row in await cursor2.fetchall():
        job.results.append(
            FunctionResult(name=fr_row["name"], code=fr_row["code"], mermaid=fr_row["mermaid"])
        )
    return job


async def all_jobs() -> list[Job]:
    cursor = await _conn().execute("SELECT * FROM jobs ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    job_ids = [row["job_id"] for row in rows]

    # Fetch all function results in one query instead of N+1
    results_by_job: dict[str, list[FunctionResult]] = {jid: [] for jid in job_ids}
    if job_ids:
        placeholders = ",".join("?" for _ in job_ids)
        fr_cursor = await _conn().execute(
            f"SELECT * FROM function_results WHERE job_id IN ({placeholders}) ORDER BY job_id, func_index",
            job_ids,
        )
        for fr_row in await fr_cursor.fetchall():
            results_by_job[fr_row["job_id"]].append(
                FunctionResult(name=fr_row["name"], code=fr_row["code"], mermaid=fr_row["mermaid"])
            )

    jobs: list[Job] = []
    for row in rows:
        job = Job(
            job_id=row["job_id"],
            code=row["code"],
            model=row["model"],
            diagram_mode=row["diagram_mode"],
            status=JobStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            total_functions=row["total_functions"],
            processed_functions=row["processed_functions"],
            error_message=row["error_message"],
        )
        job.results = results_by_job.get(row["job_id"], [])
        jobs.append(job)
    return jobs


async def update_job_status(job_id: str, status: JobStatus, error_message: str | None = None) -> None:
    await _conn().execute(
        "UPDATE jobs SET status = ?, error_message = ? WHERE job_id = ?",
        (status.value, error_message, job_id),
    )
    await _conn().commit()


async def update_job_counts(
    job_id: str,
    total_functions: int | None = None,
    processed_functions: int | None = None,
) -> None:
    if total_functions is not None:
        await _conn().execute(
            "UPDATE jobs SET total_functions = ? WHERE job_id = ?",
            (total_functions, job_id),
        )
    if processed_functions is not None:
        await _conn().execute(
            "UPDATE jobs SET processed_functions = ? WHERE job_id = ?",
            (processed_functions, job_id),
        )
    await _conn().commit()


async def add_function_result(
    job_id: str, func_index: int, name: str, code: str, mermaid: str
) -> None:
    await _conn().execute(
        "INSERT INTO function_results (job_id, func_index, name, code, mermaid) VALUES (?, ?, ?, ?, ?)",
        (job_id, func_index, name, code, mermaid),
    )
    await _conn().commit()


async def update_function_mermaid(job_id: str, func_index: int, mermaid: str) -> None:
    await _conn().execute(
        "UPDATE function_results SET mermaid = ? WHERE job_id = ? AND func_index = ?",
        (mermaid, job_id, func_index),
    )
    await _conn().commit()
