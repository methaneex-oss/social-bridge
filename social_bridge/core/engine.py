"""Publish engine: schedules and executes posts across platforms."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

log = logging.getLogger(__name__)


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class PublishResult:
    """Result of publishing to a single platform."""

    platform: str
    post_id: Optional[str] = None
    url: Optional[str] = None
    status: str = "published"
    error: Optional[str] = None


@dataclass
class PublishJob:
    """A single publish job across multiple platforms."""

    id: str
    title: str
    description: str
    file_path: Optional[str]
    platforms: List[str]
    publish_at: Optional[datetime] = None
    status: JobStatus = JobStatus.QUEUED
    results: Dict[str, PublishResult] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    scheduled_for: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "platforms": self.platforms,
            "status": self.status.value,
            "results": {
                k: {"platform": v.platform, "post_id": v.post_id, "url": v.url,
                    "status": v.status, "error": v.error}
                for k, v in self.results.items()
            },
            "created_at": self.created_at.isoformat(),
            "scheduled_for": self.scheduled_for.isoformat() if self.scheduled_for else None,
            "retry_count": self.retry_count,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PublishJob":
        return cls(
            id=data["id"],
            title=data["title"],
            description=data.get("description", ""),
            file_path=data.get("file_path"),
            platforms=data.get("platforms", []),
            status=JobStatus(data.get("status", "queued")),
            results={
                k: PublishResult(
                    platform=v.get("platform", k),
                    post_id=v.get("post_id"),
                    url=v.get("url"),
                    status=v.get("status", "published"),
                    error=v.get("error"),
                )
                for k, v in data.get("results", {}).items()
            },
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at")
            else datetime.now(timezone.utc),
            scheduled_for=datetime.fromisoformat(data["scheduled_for"]) if data.get("scheduled_for") else None,
            retry_count=data.get("retry_count", 0),
        )


class PublishEngine:
    """Manages publish jobs, queues, and platform routing."""

    def __init__(self, storage_path: Path = Path("data/jobs.json")):
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.jobs: Dict[str, PublishJob] = self._load()

    def _load(self) -> Dict[str, PublishJob]:
        if not self.storage_path.exists():
            return {}
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
            return {k: PublishJob.from_dict(v) for k, v in raw.items()}
        except (json.JSONDecodeError, KeyError):
            return {}

    def _save(self) -> None:
        data = {k: v.to_dict() for k, v in self.jobs.items()}
        self.storage_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def create_job(
        self,
        title: str,
        description: str = "",
        file_path: Optional[str] = None,
        platforms: Optional[List[str]] = None,
        scheduled_for: Optional[datetime] = None,
    ) -> PublishJob:
        job_id = f"job-{uuid.uuid4().hex[:8]}"
        job = PublishJob(
            id=job_id,
            title=title,
            description=description,
            file_path=file_path,
            platforms=platforms or ["youtube"],
            scheduled_for=scheduled_for,
        )
        self.jobs[job_id] = job
        self._save()
        log.info(f"Created publish job {job_id}: {title}")
        return job

    def get_job(self, job_id: str) -> Optional[PublishJob]:
        return self.jobs.get(job_id)

    def list_jobs(self, status: Optional[JobStatus] = None) -> List[PublishJob]:
        jobs = list(self.jobs.values())
        if status is not None:
            jobs = [j for j in jobs if j.status == status]
        return sorted(jobs, key=lambda j: j.created_at, reverse=True)

    def add_result(self, job_id: str, result: PublishResult) -> None:
        job = self.get_job(job_id)
        if not job:
            raise KeyError(f"Job {job_id} not found")
        job.results[result.platform] = result
        if len(job.results) == len(job.platforms):
            job.status = JobStatus.COMPLETED
            log.info(f"Job {job_id} completed across all platforms")
        self._save()

    def mark_failed(self, job_id: str, platform: str, error: str) -> None:
        job = self.get_job(job_id)
        if not job:
            raise KeyError(f"Job {job_id} not found")
        job.status = JobStatus.FAILED
        job.results[platform] = PublishResult(platform=platform, error=error)
        self._save()

    def retry_job(self, job_id: str) -> PublishJob:
        job = self.get_job(job_id)
        if not job:
            raise KeyError(f"Job {job_id} not found")
        job.status = JobStatus.RETRYING
        job.retry_count += 1
        job.results.clear()
        self._save()
        return job
