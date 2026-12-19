"""Atomic master-key rotation tests across encrypted backend records."""
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.connections import ConnectionStore
from social_bridge.jobs import JobQueue
from social_bridge.security.rotation import rotate_master_key
from social_bridge.security.secrets import SecretCipher, SecretConfigurationError


class MasterKeyRotationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "social-bridge.sqlite3"
        self.old_key = SecretCipher.generate_key()
        self.new_key = SecretCipher.generate_key()
        self.old_cipher = SecretCipher(self.old_key)
        self.environment = patch.dict(os.environ, {
            "SOCIAL_BRIDGE_DATABASE": str(self.path),
            "SOCIAL_BRIDGE_MASTER_KEY": self.old_key,
        })
        self.environment.start()
        self.connections = ConnectionStore(self.path, self.old_cipher)
        self.jobs = JobQueue(self.path, self.old_cipher)

    def tearDown(self):
        self.environment.stop()
        self.temp.cleanup()

    def test_rotation_reencrypts_connection_oauth_state_and_job_payloads(self):
        connection = self.connections.save(
            "sample", "account-1", json.dumps({"access_token": "old-access"}),
        )
        self.connections.create_oauth_state(
            "one-time-state", "sample", "http://127.0.0.1/callback",
            "pkce-verifier", "2999-01-01T00:00:00+00:00",
        )
        job = self.jobs.enqueue("sample_read", {"private": "job-argument"})
        self.jobs.claim_next("worker-1")
        self.jobs.complete(job.id, "worker-1", {"private": "job-result"})

        counts = rotate_master_key(
            self.new_key, database_path=self.path, old_key=self.old_key,
        )
        self.assertEqual(counts["connections"], 1)
        self.assertEqual(counts["oauth_states"], 1)
        self.assertEqual(counts["jobs"], 2)

        with patch.dict(os.environ, {"SOCIAL_BRIDGE_MASTER_KEY": self.new_key}):
            new_connections = ConnectionStore(self.path)
            new_jobs = JobQueue(self.path)
            self.assertEqual(
                json.loads(new_connections.get_credential(connection.id))["access_token"],
                "old-access",
            )
            self.assertEqual(new_jobs.get(job.id).arguments["private"], "job-argument")
            self.assertEqual(new_jobs.get(job.id).result["private"], "job-result")
            pending = new_connections.consume_oauth_state("one-time-state")
            self.assertEqual(pending["verifier"], "pkce-verifier")

    def test_wrong_old_key_aborts_without_partial_rotation(self):
        connection = self.connections.save("sample", "account-1", "private-token")
        with self.assertRaises(SecretConfigurationError):
            rotate_master_key(
                self.new_key,
                database_path=self.path,
                old_key=SecretCipher.generate_key(),
            )
        self.assertEqual(
            self.connections.get_credential(connection.id), "private-token",
        )

    def test_legacy_plaintext_job_payloads_are_migrated_during_rotation(self):
        with sqlite3.connect(self.path) as db:
            db.execute("""
                INSERT INTO jobs (
                    id, tool_name, arguments_json, status, run_at,
                    attempts, max_attempts, result_json, error,
                    idempotency_key, created_at, updated_at
                ) VALUES (
                    'legacy-job', 'sample_read', '{"legacy":"argument"}',
                    'queued', '2999-01-01T00:00:00+00:00',
                    0, 1, '{"legacy":"result"}', 'legacy error',
                    NULL, '2026-01-01T00:00:00+00:00',
                    '2026-01-01T00:00:00+00:00'
                )
            """)
        counts = rotate_master_key(
            self.new_key, database_path=self.path, old_key=self.old_key,
        )
        self.assertEqual(counts["jobs"], 1)
        with patch.dict(os.environ, {"SOCIAL_BRIDGE_MASTER_KEY": self.new_key}):
            job = JobQueue(self.path).get("legacy-job")
            self.assertEqual(job.arguments, {"legacy": "argument"})
            self.assertEqual(job.result, {"legacy": "result"})
            self.assertEqual(job.error, "legacy error")


if __name__ == "__main__":
    unittest.main()
