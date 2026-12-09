from __future__ import annotations

import argparse
import asyncio
import os
import socket
import sys
import time
from pathlib import Path

import uvicorn

from webui.app import create_control_app
from webui.jobs import JobManager
from webui.preview import PreviewState, create_preview_app


def is_port_available(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(preferred: int, host: str = "127.0.0.1") -> int:
    if is_port_available(preferred, host):
        return preferred
    for p in range(preferred + 1, preferred + 100):
        if is_port_available(p, host):
            return p
    return preferred


async def test_playwright_renderer() -> bool:
    """Preflight check: launch headless Chromium, open blank page, close (FR-11)."""
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto("about:blank")
            await browser.close()
        return True
    except Exception as e:
        print(f"[Preflight Warning] Playwright headless Chromium unavailable: {e}")
        return False


async def main():
    parser = argparse.ArgumentParser(description="Website Downloader Web UI")
    parser.add_argument("--port", type=int, default=8000, help="Control UI port (default: 8000)")
    parser.add_argument("--preview-port", type=int, default=8001, help="Preview origin port (default: 8001)")
    parser.add_argument(
        "--mirrors-dir",
        type=Path,
        default=None,
        help="Path to mirrors directory. Defaults to ../mirrors if present, else ./mirrors.",
    )
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent

    # Resolve mirrors directory (use existing workspace mirrors/ if available)
    if args.mirrors_dir:
        mirrors_dir = args.mirrors_dir.resolve()
    else:
        workspace_mirrors = base_dir.parent / "mirrors"
        mirrors_dir = workspace_mirrors if workspace_mirrors.is_dir() else (base_dir / "mirrors")
    
    mirrors_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = (base_dir / "logs").resolve()
    logs_dir.mkdir(parents=True, exist_ok=True)
    static_dir = (base_dir / "webui" / "static").resolve()

    # Detect port conflicts and pick clean loopback ports
    control_port = find_free_port(args.port)
    if control_port != args.port:
        print(f"[Port Notice] Port {args.port} was occupied. Using {control_port} for Control UI.")

    preview_port = find_free_port(args.preview_port)
    if preview_port == control_port:
        preview_port = find_free_port(control_port + 1)
    if preview_port != args.preview_port:
        print(f"[Port Notice] Port {args.preview_port} was occupied. Using {preview_port} for Preview Origin.")

    print(f"=== Starting Website Downloader Web UI ===")
    print(f"Control UI:      http://127.0.0.1:{control_port}/")
    print(f"Preview Origin:  http://127.0.0.1:{preview_port}/")
    print(f"Mirrors folder:  {mirrors_dir}")
    print(f"Logs folder:     {logs_dir}")

    # 1. Preflight check
    renderer_available = await test_playwright_renderer()
    print(f"Playwright Preflight: {'READY (Chromium OK)' if renderer_available else 'NOT AVAILABLE'}")

    # 2. Shared in-memory state & managers
    preview_state = PreviewState(mirrors_dir=mirrors_dir)
    job_manager = JobManager(logs_dir=logs_dir, mirrors_dir=mirrors_dir)

    # 3. Create FastAPI apps
    control_app = create_control_app(
        job_manager=job_manager,
        preview_state=preview_state,
        mirrors_dir=mirrors_dir,
        static_dir=static_dir,
        control_port=control_port,
        preview_port=preview_port,
        renderer_available=renderer_available,
    )
    preview_app = create_preview_app(preview_state=preview_state)

    # 4. Start both Uvicorn servers in one process (PRD §9.1)
    config_control = uvicorn.Config(
        control_app,
        host="127.0.0.1",
        port=control_port,
        log_level="info",
        access_log=False,
    )
    config_preview = uvicorn.Config(
        preview_app,
        host="127.0.0.1",
        port=preview_port,
        log_level="warning",
        access_log=False,
    )

    server_control = uvicorn.Server(config_control)
    server_preview = uvicorn.Server(config_preview)

    try:
        await asyncio.gather(server_control.serve(), server_preview.serve())
    except (asyncio.CancelledError, KeyboardInterrupt):
        print("\n[Shutdown] Stopping servers and cleaning up active jobs...")
        if job_manager.active_job and job_manager.active_job.state == "running":
            await job_manager.cancel_job(job_manager.active_job.id)
        server_control.should_exit = True
        server_preview.should_exit = True


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
