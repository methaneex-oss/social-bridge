"""Worker execution and persistence tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.jobs.queue import JobQueue
from social_bridge.jobs.worker import Worker
from social_bridge.approvals import ApprovalStore
from social_bridge.integrations.registry import ConnectorManifest, IntegrationRegistry, ToolDefinition
from social_bridge.security.secrets import SecretCipher


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.queue = JobQueue(
            Path(self.temp.name) / "worker.sqlite3",
            SecretCipher(SecretCipher.generate_key()),
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_worker_run_forever_honors_stop_event(self):
        import threading
        stop = threading.Event()
        stop.set()
        worker = Worker(self.queue, "worker-stop")
        with patch.object(worker, "run_once") as run_once:
            worker.run_forever(stop_event=stop)
        run_once.assert_not_called()

    def test_worker_rejects_non_finite_poll_intervals(self):
        worker = Worker(self.queue, "worker-invalid")
        with self.assertRaisesRegex(ValueError, "finite number"):
            worker.run_forever(poll_interval=float("nan"))

    def test_worker_executes_and_persists_result(self):
        job = self.queue.enqueue("sample_tool", {"value": 4})
        with patch("social_bridge.jobs.worker.get_default_registry") as factory:
            factory.return_value.execute.return_value = {"answer": 8}
            worker = Worker(self.queue, "worker-test")
            self.assertTrue(worker.run_once())
        result = self.queue.get(job.id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result, {"answer": 8})

    def test_scheduled_write_job_consumes_operator_approval(self):
        approvals = ApprovalStore(self.queue.database_path)
        registry = IntegrationRegistry(approval_store=approvals)
        registry.register(ConnectorManifest(
            "sample", "Sample", "Write connector",
            tools=(ToolDefinition(
                "sample_write", "Write",
                {
                    "type": "object",
                    "properties": {
                        "value": {"type": "string"},
                        "approval_id": {"type": "string"},
                    },
                    "required": ["value", "approval_id"],
                },
                lambda args: {"written": args["value"]},
                risk_level="write", requires_approval=True, idempotent=False,
            ),),
        ))
        approved_arguments = {"value": "scheduled"}
        token = approvals.create("sample", "sample_write", approved_arguments)
        job = self.queue.enqueue(
            "sample_write", {**approved_arguments, "approval_id": token},
        )
        with patch("social_bridge.jobs.worker.get_default_registry", return_value=registry):
            self.assertTrue(Worker(self.queue, "approved-worker").run_once())
        result = self.queue.get(job.id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result, {"written": "scheduled"})
        with self.assertRaises(PermissionError):
            approvals.consume(token, "sample", "sample_write", approved_arguments)

    def test_worker_persists_failure_without_retry(self):
        job = self.queue.enqueue("sample_tool", {})
        with patch("social_bridge.jobs.worker.get_default_registry") as factory:
            factory.return_value.execute.side_effect = RuntimeError("provider unavailable")
            worker = Worker(self.queue, "worker-test")
            self.assertTrue(worker.run_once())
        result = self.queue.get(job.id)
        self.assertEqual(result.status, "failed")
        self.assertIn("provider execution failed", result.error)\n        self.assertNotIn("provider unavailable", result.error)
        self.assertFalse(worker.run_once())


if __name__ == "__main__":
    unittest.main()
