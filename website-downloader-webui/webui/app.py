from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from .jobs import JobManager
from .preview import PreviewState
from .validation import ValidationError, validate_and_build_cli_args


class StartJobRequest(BaseModel):
    url: str
    folder_name: str
    preset: Optional[str] = "single"
    max_pages: int = 1
    max_depth: Optional[int] = 0
    threads: int = 6
    page_threads: int = 1
    delay: float = 0.0
    render_js: bool = True
    download_external_assets: bool = True
    render_wait_until: str = "networkidle"
    render_timeout_ms: int = 30000
    respect_robots: bool = False
    update: bool = False


class SelectMirrorRequest(BaseModel):
    folder: str = Field(..., min_length=1)


def create_control_app(
    job_manager: JobManager,
    preview_state: PreviewState,
    mirrors_dir: Path,
    static_dir: Path,
    control_port: int,
    preview_port: int,
    renderer_available: bool = True,
) -> FastAPI:
    launch_token = secrets.token_hex(16)

    app = FastAPI(
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        title="Website Downloader Control Origin",
    )

    # SEC-2: Request Protection for State-Changing Actions
    def verify_request_security(
        request: Request,
        x_ui_token: Optional[str] = None,
    ) -> None:
        host = request.headers.get("host", "")
        if not (host.startswith("127.0.0.1") or host.startswith("localhost")):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Invalid Host header.")

        origin = request.headers.get("origin", "")
        valid_origins = (
            f"http://127.0.0.1:{control_port}",
            f"http://localhost:{control_port}",
        )
        if origin and not any(origin.startswith(vo) for vo in valid_origins):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Invalid Origin header.")

        if x_ui_token != launch_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Invalid or missing UI token.")

    @app.get("/", response_class=HTMLResponse)
    async def get_index():
        index_file = static_dir / "index.html"
        if not index_file.is_file():
            return HTMLResponse("<h1>UI static file missing.</h1>", status_code=500)
        
        raw_html = index_file.read_text(encoding="utf-8")
        
        # Inject client config and random launch token securely
        injection = (
            f"<script>"
            f"window.__CONFIG__ = {{"
            f"  token: '{launch_token}',"
            f"  controlPort: {control_port},"
            f"  previewPort: {preview_port},"
            f"  previewUrl: 'http://127.0.0.1:{preview_port}/',"
            f"  rendererAvailable: {'true' if renderer_available else 'false'},"
            f"}};"
            f"</script>"
        )
        injected_html = raw_html.replace("<!-- INJECT_CONFIG -->", injection)
        return HTMLResponse(injected_html)

    @app.get("/api/config")
    async def get_config():
        return {
            "cli_available": True,
            "renderer_available": renderer_available,
            "control_port": control_port,
            "preview_port": preview_port,
            "preview_url": f"http://127.0.0.1:{preview_port}/",
            "preview_selected": preview_state.selected,
            "mirrors_dir": str(mirrors_dir),
            "defaults": {
                "max_pages": 50,
                "threads": 6,
                "page_threads": 1,
                "delay": 0.0,
                "respect_robots": False,
                "render_wait_until": "networkidle",
                "render_timeout_ms": 30000,
            },
        }

    @app.post("/api/jobs", status_code=status.HTTP_201_CREATED)
    async def start_job(
        body: StartJobRequest,
        request: Request,
        x_ui_token: Optional[str] = Header(None, alias="X-UI-Token"),
    ):
        verify_request_security(request, x_ui_token)

        try:
            folder_name, dest_path, cli_args = validate_and_build_cli_args(
                body.model_dump(), mirrors_dir
            )
        except ValidationError as e:
            raise HTTPException(status_code=e.status_code, detail=e.message)

        try:
            job = job_manager.create_job(
                url=body.url,
                folder_name=folder_name,
                dest_path=dest_path,
                cli_args=cli_args,
            )
        except RuntimeError as e:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

        # Launch async execution loop
        import asyncio
        asyncio.create_task(job_manager.run_job(job))

        return job.to_dict()

    @app.get("/api/jobs")
    async def list_jobs():
        return [job.to_dict() for job in job_manager.history]

    @app.get("/api/jobs/{job_id}")
    async def get_job_detail(job_id: str):
        job = job_manager.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        return job.to_dict()

    @app.get("/api/jobs/{job_id}/events")
    async def stream_job_events(
        job_id: str,
        request: Request,
        after: Optional[int] = 0,
    ):
        job = job_manager.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")

        # Honor Last-Event-ID header if after query param not supplied
        last_event_id = request.headers.get("last-event-id")
        after_id = after or 0
        if last_event_id and last_event_id.isdigit():
            after_id = max(after_id, int(last_event_id))

        return StreamingResponse(
            job_manager.subscribe_logs(job_id, after_id=after_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/jobs/{job_id}/cancel")
    async def cancel_job(
        job_id: str,
        request: Request,
        x_ui_token: Optional[str] = Header(None, alias="X-UI-Token"),
    ):
        verify_request_security(request, x_ui_token)
        success = await job_manager.cancel_job(job_id)
        if not success:
            raise HTTPException(status_code=400, detail="Cannot cancel job; it may not be active.")
        return {"status": "cancelling", "job_id": job_id}

    @app.get("/api/mirrors")
    async def list_mirrors():
        mirrors = []
        active_folder = (
            job_manager.active_job.folder_name
            if job_manager.active_job and job_manager.active_job.state == "running"
            else None
        )

        if mirrors_dir.is_dir():
            for item in sorted(mirrors_dir.iterdir(), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True):
                if item.is_dir():
                    has_index = (item / "index.html").is_file()
                    is_in_progress = (item.name == active_folder)
                    stat = item.stat()
                    mirrors.append({
                        "name": item.name,
                        "modified_time": stat.st_mtime,
                        "has_index": has_index,
                        "in_progress": is_in_progress,
                        "is_selected": (item.name == preview_state.selected),
                    })
        return mirrors

    @app.post("/api/preview/select")
    async def select_mirror(
        body: SelectMirrorRequest,
        request: Request,
        x_ui_token: Optional[str] = Header(None, alias="X-UI-Token"),
    ):
        verify_request_security(request, x_ui_token)

        active_folder = (
            job_manager.active_job.folder_name
            if job_manager.active_job and job_manager.active_job.state == "running"
            else None
        )
        if body.folder == active_folder:
            raise HTTPException(status_code=422, detail="Cannot select a mirror that is currently in progress.")

        try:
            preview_state.select(body.folder)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

        return {
            "selected": preview_state.selected,
            "preview_url": f"http://127.0.0.1:{preview_port}/",
        }

    return app
