from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

# Mandatory Windows .mjs MIME registration (PRD §9.2)
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("font/woff2", ".woff2")


class PreviewState:
    def __init__(self, mirrors_dir: Path):
        self.mirrors_dir = mirrors_dir.resolve()
        self.selected: Optional[str] = None

    def select(self, folder_name: str) -> None:
        target = (self.mirrors_dir / folder_name).resolve()
        try:
            target.relative_to(self.mirrors_dir)
        except ValueError:
            raise ValueError("Target folder escapes mirrors directory.")
        if not target.is_dir():
            raise ValueError(f"Target mirror '{folder_name}' does not exist.")
        self.selected = folder_name


def create_preview_app(preview_state: PreviewState) -> FastAPI:
    app = FastAPI(
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        title="Website Downloader Preview Origin",
    )

    @app.get("/{file_path:path}")
    async def serve_preview(file_path: str = ""):
        if not preview_state.selected:
            return HTMLResponse(
                "<!DOCTYPE html><html><body style='font-family:sans-serif;padding:2rem;text-align:center;'>"
                "<h2>No Mirror Selected</h2>"
                "<p>Go to the control UI and click <strong>Preview</strong> on a completed mirror.</p>"
                "</body></html>",
                status_code=404,
            )

        base_dir = (preview_state.mirrors_dir / preview_state.selected).resolve()
        target = (base_dir / file_path).resolve()

        # Path confinement check (SEC-4)
        try:
            target.relative_to(base_dir)
        except ValueError:
            raise HTTPException(status_code=403, detail="Forbidden: Path traversal detected.")

        if target.is_dir():
            index_file = target / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            
            # Directory listing if no index.html
            items = []
            try:
                for entry in sorted(os.scandir(target), key=lambda e: (not e.is_dir(), e.name)):
                    rel_item = (Path(file_path) / entry.name).as_posix().lstrip("/")
                    display_name = f"{entry.name}/" if entry.is_dir() else entry.name
                    items.append(f"<li><a href='/{rel_item}'>{display_name}</a></li>")
            except OSError:
                pass

            html = (
                f"<!DOCTYPE html><html><head><title>Index of /{file_path}</title></head>"
                f"<body style='font-family:monospace;padding:1.5rem;'>"
                f"<h2>Index of /{file_path}</h2>"
                f"<hr><ul>{''.join(items) if items else '<li>(Empty folder)</li>'}</ul>"
                f"</body></html>"
            )
            return HTMLResponse(html)

        if not target.is_file():
            # Fallback for hashed query-string variants (e.g., app.html requested -> app-q*.html on disk)
            candidates = list(target.parent.glob(f"{target.stem}-q*{target.suffix}"))
            if candidates and candidates[0].is_file():
                target = candidates[0]
            else:
                raise HTTPException(status_code=404, detail="File not found")

        content_type, _ = mimetypes.guess_type(str(target))
        return FileResponse(target, media_type=content_type)

    return app
