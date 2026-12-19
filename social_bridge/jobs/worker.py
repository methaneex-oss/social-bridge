"""Background worker for registered integration tools."""
from __future__ import annotations

import logging
import math
import os
import socket
import threading
import time

from social_bridge.integrations import get_default_registry
from social_bridge.jobs.queue import JobQueue

log = logging.getLogger(__name__)


class Worker:
    def __init__(self, queue: JobQueue | None = None, worker_id: str | None = None):
        self.queue = queue or JobQueue()
        self.worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}"

    def _heartbeat(self, job_id: str, stop: threading.Event) -> None:
        while not stop.wait(60):
            try:
                if not self.queue.renew_lease(job_id, self.worker_id, lease_seconds=600):
                    log.error("Lost lease for job %s", job_id)
                    return
            except Exception:
                log.exception("Could not renew lease for job %s", job_id)
                return

    def run_once(self) -> bool:
        self.queue.recover_expired()
        job = self.queue.claim_next(self.worker_id, lease_seconds=600)
        if job is None:
            return False
        stop = threading.Event()
        heartbeat = threading.Thread(
            target=self._heartbeat, args=(job.id, stop), daemon=True,
        )
        heartbeat.start()
        try:
            result = get_default_registry().execute(
                job.tool_name, job.arguments, actor_id=f"worker:{self.worker_id}",
            )
            self.queue.complete(job.id, self.worker_id, result)
            log.info("Job %s completed", job.id)
        except Exception as exc:
            log.error("Job %s failed (%s)", job.id, type(exc).__name__)
            try:
                self.queue.fail(
                    job.id, self.worker_id,
                    f"{type(exc).__name__}: provider execution failed; inspect secure local diagnostics.",
                )
            except RuntimeError:
                log.error("Could not persist failure because job %s lease was lost", job.id)
        finally:
            stop.set()
            heartbeat.join(timeout=2)
        return True

    def run_forever(
        self, poll_interval: float = 2.0,
        stop_event: threading.Event | None = None,
    ) -> None:
        if not math.isfinite(poll_interval) or poll_interval < 0.1:
            raise ValueError("poll_interval must be a finite number of at least 0.1 seconds")
        stop_event = stop_event or threading.Event()
        log.info("Worker %s started", self.worker_id)
        while not stop_event.is_set():
            if not self.run_once():
                stop_event.wait(poll_interval)
        log.info("Worker %s stopped", self.worker_id)
