"""Shared job model and state definitions."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Job:
    id: str
    job_type: str
    payload: Any
    status: str
    priority: int
    attempts: int
    max_attempts: int
    created_at: str
    scheduled_at: float
    started_at: str | None
    finished_at: str | None
    result: Any
    error: str | None

    @classmethod
    def from_row(cls, row) -> "Job":
        import json

        return cls(
            id=row["id"],
            job_type=row["job_type"],
            payload=json.loads(row["payload"]),
            status=row["status"],
            priority=row["priority"],
            attempts=row["attempts"],
            max_attempts=row["max_attempts"],
            created_at=row["created_at"],
            scheduled_at=row["scheduled_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            result=json.loads(row["result"]) if row["result"] is not None else None,
            error=row["error"],
        )
