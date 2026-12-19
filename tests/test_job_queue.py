"""Durable queue contract tests."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from social_bridge.jobs.queue import JobQueue
from social_bridge.security.secrets import SecretCipher


class JobQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "jobs.sqlite3"
        self.cipher = SecretCipher(SecretCipher.generate_key())
        self.queue = JobQueue(self.path, self.cipher)

    def tearDown(self):
        self.temp.cleanup()

    def test_enqueue_and_idempotency(self):
        first = self.queue.enqueue("sample_tool", {"x": 1}, idempotency_key="same")
        second = self.queue.enqueue("sample_tool", {"x": 1}, idempotency_key="same")
        self.assertEqual(first.id, second.id)
        with self.assertRaisesRegex(ValueError, "different job content"):
            self.queue.enqueue("sample_tool", {"x": 2}, idempotency_key="same")

    def test_due_job_can_be_claimed_and_completed(self):
        job = self.queue.enqueue("sample_tool", {"x": 1})
        claimed = self.queue.claim_next("worker-1")
        self.assertEqual(claimed.id, job.id)
        self.assertEqual(claimed.status, "running")
        completed = self.queue.complete(job.id, "worker-1", {"ok": True})
        self.assertEqual(completed.status, "succeeded")
        self.assertEqual(completed.result, {"ok": True})

    def test_job_arguments_and_results_are_encrypted_at_rest(self):
        job = self.queue.enqueue("sample_tool", {"api_token": "very-secret"})
        claimed = self.queue.claim_next("worker-1")
        self.queue.complete(job.id, "worker-1", {"private": "result-secret"})
        raw = self.path.read_bytes()
        self.assertNotIn(b"very-secret", raw)
        self.assertNotIn(b"result-secret", raw)
        self.assertEqual(self.queue.get(job.id).arguments["api_token"], "very-secret")
        self.assertEqual(self.queue.get(job.id).result["private"], "result-secret")
        self.assertIsNone(self.queue.list()[0].arguments)

    def test_concurrent_workers_cannot_claim_the_same_job(self):
        job = self.queue.enqueue("sample_tool", {})
        def claim(index):
            return self.queue.claim_next(f"worker-{index}")
        with ThreadPoolExecutor(max_workers=8) as pool:
            claimed = list(pool.map(claim, range(8)))
        successful = [item for item in claimed if item is not None]
        self.assertEqual(len(successful), 1)
        self.assertEqual(successful[0].id, job.id)

    def test_legacy_plaintext_job_payloads_are_migrated(self):
        job = self.queue.enqueue("sample_tool", {"old": True})
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE jobs SET arguments_json=?, result_json=?, error=?, status='failed' WHERE id=?",
                ('{"legacy":"argument"}', '{"legacy":"result"}', "legacy error", job.id),
            )
        migrated = JobQueue(self.path, self.cipher)
        record = migrated.get(job.id)
        self.assertEqual(record.arguments, {"legacy": "argument"})
        self.assertEqual(record.result, {"legacy": "result"})
        self.assertEqual(record.error, "legacy error")
        with sqlite3.connect(self.path) as db:
            raw = db.execute("SELECT arguments_json, result_json, error FROM jobs WHERE id=?", (job.id,)).fetchone()
        self.assertIsInstance(raw[0], bytes)
        self.assertIsInstance(raw[1], bytes)
        self.assertIsInstance(raw[2], bytes)

    def test_future_job_is_not_claimed(self):
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        self.queue.enqueue("sample_tool", {}, run_at=future)
        self.assertIsNone(self.queue.claim_next("worker-1"))

    def test_expired_lease_becomes_interrupted_not_automatically_requeued(self):
        job = self.queue.enqueue("sample_tool", {})
        claimed = self.queue.claim_next("worker-1")
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job.id),
            )
        self.assertEqual(self.queue.recover_expired(), 1)
        interrupted = self.queue.get(job.id)
        self.assertEqual(interrupted.status, "interrupted")
        self.assertIsNone(self.queue.claim_next("worker-2"))

    def test_manual_retry_required_after_interruption(self):
        job = self.queue.enqueue("sample_tool", {})
        self.queue.claim_next("worker-1")
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job.id),
            )
        self.queue.recover_expired()
        retried = self.queue.retry(job.id, confirm_external_state_checked=True)
        self.assertEqual(retried.status, "queued")

    def test_write_job_retry_requires_and_replaces_consumed_approval(self):
        job = self.queue.enqueue("sample_write", {
            "value": "write", "approval_id": "consumed-token",
        })
        self.queue.claim_next("worker-1")
        self.queue.fail(job.id, "worker-1", "provider rejected request")
        with self.assertRaisesRegex(ValueError, "fresh approval_id"):
            self.queue.retry(job.id, confirm_external_state_checked=True)
        retried = self.queue.retry(
            job.id, confirm_external_state_checked=True, approval_id="fresh-token",
        )
        self.assertEqual(retried.arguments["approval_id"], "fresh-token")

    def test_retry_requires_explicit_external_state_confirmation(self):
        job = self.queue.enqueue("sample_tool", {})
        self.queue.claim_next("worker-1")
        self.queue.fail(job.id, "worker-1", "provider unavailable")
        with self.assertRaisesRegex(ValueError, "Explicitly confirm"):
            self.queue.retry(job.id)
        self.assertEqual(self.queue.get(job.id).status, "failed")

    def test_invalid_job_metadata_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "normalized string"):
            self.queue.enqueue(" sample_tool", {})
        with self.assertRaisesRegex(ValueError, "idempotency_key"):
            self.queue.enqueue("sample_tool", {}, idempotency_key="x" * 256)
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.queue.enqueue(
                "sample_tool", {},
                run_at=datetime(2026, 12, 20, 10, 0, 0),
            )
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.queue.enqueue("sample_tool", {}, run_at="tomorrow")
        with self.assertRaisesRegex(ValueError, "status must be one"):
            self.queue.list(status="unknown")

    def test_automatic_retries_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Automatic retries are disabled"):
            self.queue.enqueue("sample_tool", {}, max_attempts=3)

    def test_lease_owner_must_match_to_complete(self):
        job = self.queue.enqueue("sample_tool", {})
        self.queue.claim_next("worker-1")
        with self.assertRaisesRegex(RuntimeError, "lease lost"):
            self.queue.complete(job.id, "worker-2", {})


if __name__ == "__main__":
    unittest.main()
