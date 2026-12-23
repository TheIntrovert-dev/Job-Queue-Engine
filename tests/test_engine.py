"""Tests for the persistent job queue."""

import tempfile
import unittest
from pathlib import Path

from src.database import JobDatabase


class JobDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test.db")
        self.database = JobDatabase(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_enqueue_and_retrieve(self):
        job = self.database.enqueue("uppercase", "hello")
        loaded = self.database.get(job.id)
        self.assertEqual(loaded.payload, "hello")
        self.assertEqual(loaded.status, "queued")

    def test_claim_increments_attempts(self):
        job = self.database.enqueue("uppercase", "hello")
        claimed = self.database.claim_next()
        self.assertEqual(claimed.id, job.id)
        self.assertEqual(claimed.status, "running")
        self.assertEqual(claimed.attempts, 1)

    def test_priority_order(self):
        low = self.database.enqueue("uppercase", "low", priority=1)
        high = self.database.enqueue("uppercase", "high", priority=9)
        claimed = self.database.claim_next()
        self.assertEqual(claimed.id, high.id)

    def test_complete(self):
        job = self.database.enqueue("uppercase", "hello")
        self.database.claim_next()
        self.database.complete(job.id, "HELLO")
        self.assertEqual(self.database.get(job.id).status, "completed")
        self.assertEqual(self.database.get(job.id).result, "HELLO")

    def test_scheduled_job_not_claimed_early(self):
        job = self.database.enqueue("uppercase", "later", delay=60)
        self.assertIsNone(self.database.claim_next())
        self.assertEqual(self.database.get(job.id).status, "queued")

    def test_retry_failed_job(self):
        job = self.database.enqueue("uppercase", "hello")
        self.database.claim_next()
        claimed = self.database.get(job.id)
        self.database.fail_or_retry(claimed, "test error")
        self.assertEqual(self.database.get(job.id).status, "queued")


if __name__ == "__main__":
    unittest.main()
