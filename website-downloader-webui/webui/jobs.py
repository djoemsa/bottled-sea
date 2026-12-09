from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator, Optional

import psutil

_ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


@dataclass
class LogEntry:
    id: int
    text: str
    timestamp: str


@dataclass
class Job:
    id: str
    url: str
    folder_name: str
    dest_path: Path
    cli_args: list[str]
    state: str = "running"  # running, succeeded, failed, cancelled
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    ended_at: Optional[float] = None
    exit_code: Optional[int] = None
    warnings: list[str] = field(default_factory=list)
    error: Optional[str] = None
    cancel_requested: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "url": self.url,
            "folder_name": self.folder_name,
            "dest_path": str(self.dest_path),
            "state": self.state,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration": (
                (self.ended_at or time.time()) - (self.started_at or self.created_at)
            ),
            "exit_code": self.exit_code,
            "warnings": self.warnings,
            "error": self.error,
        }


class JobManager:
    def __init__(self, logs_dir: Path, mirrors_dir: Path, max_ring_buffer: int = 5000):
        self.logs_dir = logs_dir.resolve()
        self.mirrors_dir = mirrors_dir.resolve()
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.mirrors_dir.mkdir(parents=True, exist_ok=True)
        self.max_ring_buffer = max_ring_buffer

        self.active_job: Optional[Job] = None
        self.active_process: Optional[asyncio.subprocess.Process] = None
        self.history: list[Job] = []

        self.log_buffers: dict[str, list[LogEntry]] = {}
        self.log_listeners: dict[str, list[asyncio.Queue[Optional[LogEntry]]]] = {}
        self._next_log_id: dict[str, int] = {}

    def get_job(self, job_id: str) -> Optional[Job]:
        if self.active_job and self.active_job.id == job_id:
            return self.active_job
        for job in self.history:
            if job.id == job_id:
                return job
        return None

    def create_job(self, url: str, folder_name: str, dest_path: Path, cli_args: list[str]) -> Job:
        if self.active_job and self.active_job.state == "running":
            raise RuntimeError("Another job is currently running.")

        job_id = f"job-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        job = Job(
            id=job_id,
            url=url,
            folder_name=folder_name,
            dest_path=dest_path,
            cli_args=cli_args,
        )
        self.active_job = job
        self.history.insert(0, job)
        if len(self.history) > 50:
            self.history.pop()

        self.log_buffers[job_id] = []
        self.log_listeners[job_id] = []
        self._next_log_id[job_id] = 1

        return job

    def append_log(self, job_id: str, raw_line: str) -> None:
        clean_line = _ANSI_RE.sub("", raw_line).strip("\r\n")
        if not clean_line and not raw_line.strip():
            return

        next_id = self._next_log_id.get(job_id, 1)
        self._next_log_id[job_id] = next_id + 1

        entry = LogEntry(
            id=next_id,
            text=clean_line,
            timestamp=datetime.now().strftime("%H:%M:%S"),
        )

        # In-memory ring buffer
        buf = self.log_buffers.setdefault(job_id, [])
        buf.append(entry)
        if len(buf) > self.max_ring_buffer:
            buf.pop(0)

        # File append
        log_file = self.logs_dir / f"{job_id}.log"
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"[{entry.timestamp}] {clean_line}\n")
        except OSError:
            pass

        # Broadcast to active SSE listeners
        listeners = self.log_listeners.get(job_id, [])
        for q in listeners:
            try:
                q.put_nowait(entry)
            except asyncio.QueueFull:
                pass

    async def run_job(self, job: Job) -> None:
        job.started_at = time.time()
        self.append_log(job.id, f"Starting crawl for {job.url}")
        self.append_log(job.id, f"Output destination: {job.dest_path}")
        self.append_log(job.id, f"Command: {' '.join(job.cli_args)}")

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        try:
            # Run in logs_dir so web_scraper.log is contained
            proc = await asyncio.create_subprocess_exec(
                *job.cli_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(self.logs_dir),
                env=env,
            )
            self.active_process = proc

            while True:
                line_bytes = await proc.stdout.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace")
                self.append_log(job.id, line)

            exit_code = await proc.wait()
            job.exit_code = exit_code

        except Exception as exc:
            job.error = str(exc)
            job.exit_code = -1
            self.append_log(job.id, f"Process execution error: {exc}")
        finally:
            self.active_process = None
            job.ended_at = time.time()
            self._finalize_job(job)

    def _finalize_job(self, job: Job) -> None:
        if job.cancel_requested:
            job.state = "cancelled"
            self.append_log(job.id, "Job was cancelled by user.")
        elif job.exit_code != 0:
            job.state = "failed"
            self.append_log(job.id, f"Job failed with exit code {job.exit_code}.")
        else:
            # Check non-empty output folder (FR-17)
            if not job.dest_path.is_dir() or not any(job.dest_path.iterdir()):
                job.state = "failed"
                job.error = "No output produced"
                self.append_log(job.id, "Job failed: output folder is missing or empty.")
            else:
                job.state = "succeeded"
                self.append_log(job.id, "Job finished successfully.")

                # Check root index.html
                if not (job.dest_path / "index.html").is_file():
                    warn = "No index.html found at mirror root; preview may not work."
                    job.warnings.append(warn)
                    self.append_log(job.id, f"WARNING: {warn}")

        # Signal completion to listeners
        listeners = self.log_listeners.get(job.id, [])
        for q in listeners:
            try:
                q.put_nowait(None)
            except asyncio.QueueFull:
                pass

    async def cancel_job(self, job_id: str) -> bool:
        if not self.active_job or self.active_job.id != job_id:
            return False
        if self.active_job.state != "running":
            return False

        job = self.active_job
        job.cancel_requested = True
        self.append_log(job.id, "Cancellation requested. Terminating process tree...")

        proc = self.active_process
        if proc and proc.returncode is None:
            pid = proc.pid
            try:
                # Windows taskkill /F /T kills entire descendant tree including Chrome
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                else:
                    parent = psutil.Process(pid)
                    for child in parent.children(recursive=True):
                        child.terminate()
                    parent.terminate()
            except Exception as e:
                self.append_log(job.id, f"Process kill error: {e}")
                try:
                    proc.kill()
                except Exception:
                    pass

        return True

    def get_logs_after(self, job_id: str, after_id: int = 0) -> list[LogEntry]:
        buf = self.log_buffers.get(job_id, [])
        if after_id <= 0:
            return list(buf)
        return [entry for entry in buf if entry.id > after_id]

    async def subscribe_logs(self, job_id: str, after_id: int = 0) -> AsyncGenerator[str, None]:
        q: asyncio.Queue[Optional[LogEntry]] = asyncio.Queue()
        listeners = self.log_listeners.setdefault(job_id, [])
        listeners.append(q)

        try:
            # Replay historical logs
            for entry in self.get_logs_after(job_id, after_id):
                yield f"id: {entry.id}\nevent: log\ndata: {entry.text}\n\n"

            job = self.get_job(job_id)
            if job and job.state != "running":
                yield f"event: status\ndata: {job.state}\n\n"
                return

            while True:
                try:
                    entry = await asyncio.wait_for(q.get(), timeout=15.0)
                    if entry is None:
                        # Job completed
                        job = self.get_job(job_id)
                        state = job.state if job else "finished"
                        yield f"event: status\ndata: {state}\n\n"
                        break
                    yield f"id: {entry.id}\nevent: log\ndata: {entry.text}\n\n"
                except asyncio.TimeoutError:
                    # 15-second heartbeat
                    yield ": heartbeat\n\n"
        finally:
            if q in listeners:
                listeners.remove(q)
