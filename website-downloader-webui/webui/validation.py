from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_SAFE_FOLDER_RE = re.compile(r"^[a-zA-Z0-9_\-\.]+$")
_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class ValidationError(Exception):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_url(url: str | None) -> str:
    if not url or not isinstance(url, str):
        raise ValidationError("Target URL is required.")
    url = url.strip()
    if any(c.isspace() for c in url):
        raise ValidationError("Target URL must not contain spaces.")
    if url.startswith("-"):
        raise ValidationError("Target URL cannot start with a hyphen.")
    
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValidationError("URL must use http or https scheme.")
    if not parsed.netloc:
        raise ValidationError("URL must contain a valid domain name.")
    return url


def validate_folder_name(name: str | None, mirrors_dir: Path, update: bool = False) -> tuple[str, Path]:
    if not name or not isinstance(name, str):
        raise ValidationError("Output folder name is required.")
    name = name.strip()
    
    if not _SAFE_FOLDER_RE.match(name) or name in (".", ".."):
        raise ValidationError("Folder name may only contain alphanumeric characters, hyphens, underscores, and dots.")
    
    if name.upper() in _WINDOWS_RESERVED:
        raise ValidationError(f"'{name}' is a reserved Windows filename.")
    
    dest_path = (mirrors_dir / name).resolve()
    
    # Path confinement check (SEC-4)
    try:
        dest_path.relative_to(mirrors_dir.resolve())
    except ValueError:
        raise ValidationError("Output path escapes the allowed mirrors directory.")
    
    if dest_path.exists() and not update:
        raise ValidationError(
            f"Output folder '{name}' already exists. Please choose a different name or enable Update mode.",
            status_code=422,
        )
    
    return name, dest_path


def validate_and_build_cli_args(data: dict[str, Any], mirrors_dir: Path) -> tuple[str, Path, list[str]]:
    url = validate_url(data.get("url"))
    update = bool(data.get("update", False))
    folder_name, dest_path = validate_folder_name(data.get("folder_name"), mirrors_dir, update=update)

    # Numerical validation
    max_pages = data.get("max_pages", 50)
    if not isinstance(max_pages, int) or max_pages < 1:
        raise ValidationError("Maximum pages must be an integer >= 1.")

    max_depth = data.get("max_depth", None)
    if max_depth is not None:
        if not isinstance(max_depth, int) or max_depth < 0:
            raise ValidationError("Maximum depth must be an integer >= 0 (or null for unlimited).")

    threads = data.get("threads", 6)
    if not isinstance(threads, int) or threads < 1:
        raise ValidationError("Threads must be an integer >= 1.")

    page_threads = data.get("page_threads", 1)
    if not isinstance(page_threads, int) or page_threads < 1:
        raise ValidationError("Page threads must be an integer >= 1.")

    delay = data.get("delay", 0.0)
    if not isinstance(delay, (int, float)) or delay < 0:
        raise ValidationError("Delay must be a number >= 0.0.")

    render_js = bool(data.get("render_js", False))
    download_external = bool(data.get("download_external_assets", True))
    respect_robots = bool(data.get("respect_robots", False))

    render_wait_until = data.get("render_wait_until", "networkidle")
    if render_wait_until not in ("commit", "domcontentloaded", "load", "networkidle"):
        raise ValidationError("Invalid render wait condition.")

    render_timeout_ms = data.get("render_timeout_ms", 30000)
    if not isinstance(render_timeout_ms, int) or render_timeout_ms < 1:
        raise ValidationError("Render timeout must be >= 1 ms.")

    # Universal invocation command list (SEC-3, §8.1)
    cli_args = [
        sys.executable,
        "-m",
        "website_downloader",
        "--url",
        url,
        "--destination",
        str(dest_path),
        "--max-pages",
        str(max_pages),
    ]

    if max_depth is not None:
        cli_args.extend(["--max-depth", str(max_depth)])

    cli_args.extend(["--threads", str(threads)])

    if render_js:
        cli_args.append("--render-js")
        cli_args.extend(["--render-wait-until", render_wait_until])
        cli_args.extend(["--render-timeout-ms", str(render_timeout_ms)])
        cli_args.extend(["--page-threads", "1"])  # Render JS locked to 1
    else:
        cli_args.extend(["--page-threads", str(page_threads)])

    if download_external:
        cli_args.append("--download-external-assets")

    if delay > 0:
        cli_args.extend(["--delay", str(delay)])

    if respect_robots:
        cli_args.append("--respect-robots")

    if update:
        cli_args.append("--update")

    return folder_name, dest_path, cli_args
