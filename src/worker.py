"""Threaded background workers."""

import json
import threading
import time
import traceback

from src.handlers import HANDLERS


class WorkerPool:
    def __init__(self, database, worker_count=1, poll_interval=0.5):
        if worker_count < 1 or worker_count > 32:
            raise ValueError("worker_count must be between 1 and 32.")
        self.database = database
        self.worker_count = worker_count
        self.poll_interval = poll_interval
        self.stop_event = threading.Event()
        self.threads = []

    def _execute(self, job):
        handler = HANDLERS.get(job.job_type)
        if handler is None:
            self.database.fail_or_retry(
                job, f"No handler registered for job type: {job.job_type}"
            )
            return

        try:
            payload = job.payload
            if job.job_type == "fail_once":
                payload = {"value": payload, "_attempt": job.attempts}
            result = handler(payload)
            # Ensure results can be persisted as JSON.
            json.dumps(result)
            self.database.complete(job.id, result)
            print(f"[{threading.current_thread().name}] COMPLETED {job.id}")
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            self.database.fail_or_retry(job, message)
            print(f"[{threading.current_thread().name}] ERROR {job.id}: {message}")

    def _run(self):
        while not self.stop_event.is_set():
            job = self.database.claim_next()
            if job is None:
                self.stop_event.wait(self.poll_interval)
                continue
            print(
                f"[{threading.current_thread().name}] RUNNING "
                f"{job.id} ({job.job_type}), attempt {job.attempts}"
            )
            self._execute(job)

    def start(self):
        recovered = self.database.recover_stale()
        if recovered:
            print(f"Recovered {recovered} stale job(s).")
        print(
            f"Starting {self.worker_count} worker(s). "
            "Press Ctrl+C to stop."
        )
        self.threads = [
            threading.Thread(
                target=self._run,
                name=f"worker-{index + 1}",
                daemon=True
            )
            for index in range(self.worker_count)
        ]
        for thread in self.threads:
            thread.start()

        try:
            while any(thread.is_alive() for thread in self.threads):
                for thread in self.threads:
                    thread.join(timeout=0.2)
        except KeyboardInterrupt:
            print("\nShutdown requested. Waiting for active jobs...")
            self.stop_event.set()
            for thread in self.threads:
                thread.join()
            print("Workers stopped.")
