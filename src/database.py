"""SQLite persistence and atomic job claiming."""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from src.models import Job


class JobDatabase:
    def __init__(self, db_path: str = "data/jobs.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    @contextmanager
    def _connection(self):
        """Yield a connection and always close it after the transaction."""
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self):
        with self._connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 0,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    created_at TEXT NOT NULL,
                    scheduled_at REAL NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    result TEXT,
                    error TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_jobs_claim
                ON jobs(status, scheduled_at, priority, created_at)
            """)

    @staticmethod
    def _now_iso():
        return datetime.now(timezone.utc).isoformat()

    def enqueue(self, job_type, payload, priority=0, max_attempts=3, delay=0):
        if not isinstance(job_type, str) or not job_type.strip():
            raise ValueError("Job type cannot be empty.")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1.")
        job_id = f"JOB-{uuid4().hex[:12].upper()}"
        created_at = self._now_iso()
        scheduled_at = time.time() + max(0, delay)

        try:
            payload_json = json.dumps(payload)
        except (TypeError, ValueError) as exc:
            raise ValueError("Job payload must be JSON-serializable.") from exc

        with self._connection() as conn:
            conn.execute("""
                INSERT INTO jobs (
                    id, job_type, payload, status, priority, attempts,
                    max_attempts, created_at, scheduled_at
                ) VALUES (?, ?, ?, 'queued', ?, 0, ?, ?, ?)
            """, (
                job_id, job_type.strip(), payload_json, int(priority),
                int(max_attempts), created_at, scheduled_at
            ))
        return self.get(job_id)

    def get(self, job_id):
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return Job.from_row(row) if row else None

    def list_jobs(self, status=None, limit=100):
        query = "SELECT * FROM jobs"
        params = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [Job.from_row(row) for row in rows]

    def claim_next(self):
        """Atomically claim the highest-priority due job."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("""
                SELECT * FROM jobs
                WHERE status = 'queued' AND scheduled_at <= ?
                ORDER BY priority DESC, created_at ASC
                LIMIT 1
            """, (time.time(),)).fetchone()

            if row is None:
                conn.commit()
                return None

            started_at = self._now_iso()
            conn.execute("""
                UPDATE jobs
                SET status = 'running', attempts = attempts + 1,
                    started_at = ?, finished_at = NULL, error = NULL
                WHERE id = ? AND status = 'queued'
            """, (started_at, row["id"]))
            updated = conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (row["id"],)
            ).fetchone()
            conn.commit()
            return Job.from_row(updated)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def complete(self, job_id, result):
        result_json = json.dumps(result)
        with self._connection() as conn:
            conn.execute("""
                UPDATE jobs SET status='completed', result=?,
                    finished_at=?, error=NULL
                WHERE id=? AND status='running'
            """, (result_json, self._now_iso(), job_id))

    def fail_or_retry(self, job: Job, error: str):
        now = self._now_iso()
        if job.attempts < job.max_attempts:
            delay = min(2 ** (job.attempts - 1), 60)
            with self._connection() as conn:
                conn.execute("""
                    UPDATE jobs SET status='queued', scheduled_at=?,
                        error=?, finished_at=NULL
                    WHERE id=? AND status='running'
                """, (time.time() + delay, error[:2000], job.id))
        else:
            with self._connection() as conn:
                conn.execute("""
                    UPDATE jobs SET status='failed', error=?, finished_at=?
                    WHERE id=? AND status='running'
                """, (error[:2000], now, job.id))

    def retry_failed(self, job_id):
        with self._connection() as conn:
            cursor = conn.execute("""
                UPDATE jobs SET status='queued', attempts=0,
                    scheduled_at=?, started_at=NULL, finished_at=NULL,
                    error=NULL, result=NULL
                WHERE id=? AND status='failed'
            """, (time.time(), job_id))
            return cursor.rowcount == 1

    def recover_stale(self, stale_after_seconds=300):
        """Re-queue jobs whose running timestamp is older than the lease."""
        cutoff = datetime.fromtimestamp(
            time.time() - stale_after_seconds, timezone.utc
        ).isoformat()
        with self._connection() as conn:
            cursor = conn.execute("""
                UPDATE jobs SET status='queued', scheduled_at=?,
                    started_at=NULL, error='Recovered after worker interruption'
                WHERE status='running' AND started_at < ?
            """, (time.time(), cutoff))
            return cursor.rowcount

    def stats(self):
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM jobs GROUP BY status"
            ).fetchall()
        result = {key: 0 for key in ("queued", "running", "completed", "failed")}
        result.update({row["status"]: row["total"] for row in rows})
        result["total"] = sum(result.values())
        return result
