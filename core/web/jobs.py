"""Arka planda süren işlerin (kurulum, araç kurulumu) takibi."""
from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

Log = Callable[[str], None]
Progress = Callable[[int, str], None]
Worker = Callable[[Log, Progress], dict]

# Biten işler arayüzün son durumu okuyabilmesi için bir süre tutulur,
# sonra bellekte birikmemeleri için silinir.
_KEEP_FINISHED_SECONDS = 15 * 60
_MAX_LOG_LINES = 2000


@dataclass
class JobState:
    id: str
    status: str = "running"  # "running" | "done" | "error"
    percent: int = 0
    stage: str = "Hazırlanıyor..."
    logs: list[str] = field(default_factory=list)
    error: str | None = None
    result: dict[str, Any] = field(default_factory=dict)
    finished_at: float | None = None

    def snapshot(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "percent": self.percent,
            "stage": self.stage,
            "logs": list(self.logs),
            "error": self.error,
            "result": dict(self.result),
        }


class JobRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, JobState] = {}

    def spawn(self, worker: Worker) -> str:
        job = JobState(id=secrets.token_hex(8))
        with self._lock:
            self._prune()
            self._jobs[job.id] = job

        def log(message: str) -> None:
            with self._lock:
                job.logs.append(str(message))
                del job.logs[:-_MAX_LOG_LINES]

        def progress(percent: int, stage: str) -> None:
            with self._lock:
                job.percent = max(0, min(100, int(percent)))
                job.stage = str(stage)

        def run() -> None:
            try:
                result = worker(log, progress)
            except Exception as exc:  # İşin hatası arayüzde gösterilir.
                with self._lock:
                    job.error = str(exc) or "İşlem tamamlanamadı."
                    job.status = "error"
                    job.finished_at = time.monotonic()
                return
            with self._lock:
                job.result = result or {}
                job.percent = 100
                job.status = "done"
                job.finished_at = time.monotonic()

        threading.Thread(target=run, daemon=True, name=f"job-{job.id}").start()
        return job.id

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.snapshot() if job else None

    def _prune(self) -> None:
        limit = time.monotonic() - _KEEP_FINISHED_SECONDS
        for job_id in [j.id for j in self._jobs.values() if j.finished_at is not None and j.finished_at < limit]:
            del self._jobs[job_id]
