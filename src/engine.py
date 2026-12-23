"""High-level job queue facade."""

from src.database import JobDatabase
from src.worker import WorkerPool


class JobQueueEngine:
    def __init__(self, db_path="data/jobs.db"):
        self.database = JobDatabase(db_path)

    def submit(self, job_type, payload, priority=0, max_attempts=3, delay=0):
        return self.database.enqueue(
            job_type=job_type,
            payload=payload,
            priority=priority,
            max_attempts=max_attempts,
            delay=delay,
        )

    def run_workers(self, count=1):
        WorkerPool(self.database, worker_count=count).start()
