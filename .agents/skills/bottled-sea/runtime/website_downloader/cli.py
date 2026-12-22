from __future__ import annotations

import argparse
import logging
import queue
import subprocess
import sys
import threading
from pathlib import Path

from .constants import LOG_FMT
from .crawler import CrawlOptions, crawl_site
from .paths import make_root
from .session_capture import (
    DEFAULT_MAX_CAPTURE_BYTES,
    CDPSessionRecorder,
    validate_capture_url,
    validate_cdp_endpoint,
)
from .urltools import normalize_external_domains

log = logging.getLogger(__name__)


def configure_logging(log_file: str = "web_scraper.log") -> None:
    logging.basicConfig(
        filename=log_file,
        level=logging.DEBUG,
        format=LOG_FMT,
        datefmt="%H:%M:%S",
        force=True,
    )
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(LOG_FMT, datefmt="%H:%M:%S"))
    logging.getLogger().addHandler(console)


def parse_cookie_header(cookie_header: str) -> dict[str, str]:
    cookies: dict[str, str] = {}
    for part in cookie_header.strip().split(";"):
        entry = part.strip()
        if not entry:
            continue
        if "=" not in entry:
            raise ValueError(f"Invalid cookie entry: {entry}")
        name, value = entry.split("=", 1)
        cookies[name.strip()] = value.strip()
    return cookies


def parse_header(header: str) -> tuple[str, str]:
    if ":" not in header:
        raise ValueError(f"Invalid header entry: {header}")
    name, value = header.split(":", 1)
    name = name.strip()
    value = value.strip()
    if not name or not value:
        raise ValueError(f"Invalid header entry: {header}")
    return name, value


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recursively mirror a website for offline use.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--url",
        action="append",
        default=[],
        help="Starting URL to crawl. Can be repeated for multiple starting points.",
    )
    parser.add_argument(
        "--url-file",
        default=None,
        metavar="FILE",
        help="Read additional starting URLs from a text file, one per line ('#' comments allowed).",
    )
    parser.add_argument(
        "--destination",
        default=None,
        help=(
            "Output folder. Defaults to a folder derived from the first URL; --capture-session "
            "requires a path under .site-mirror-captures/."
        ),
    )
    parser.add_argument("--max-pages", type=int, default=50, help="Maximum HTML pages to crawl.")
    parser.add_argument(
        "--max-depth",
        type=int,
        default=None,
        help=(
            "Maximum link depth to follow from each starting URL (0 = only the starting "
            "URLs themselves). Omit for unlimited depth, bounded only by --max-pages."
        ),
    )
    parser.add_argument("--threads", type=int, default=6, help="Concurrent asset download workers.")
    parser.add_argument(
        "--page-threads",
        type=int,
        default=1,
        help=(
            "Concurrent HTML page fetch workers. The default of 1 crawls politely; "
            "raise it to speed up large mirrors. --render-js always uses 1."
        ),
    )
    parser.add_argument(
        "--download-external-assets",
        action="store_true",
        help="Download external CDN/static assets and rewrite allowed links locally.",
    )
    parser.add_argument(
        "--external-domains",
        nargs="+",
        default=None,
        help="Whitelist external domains to download from. Implies external downloads.",
    )
    parser.add_argument(
        "--cookie",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Set cookies to send with all requests. Can be repeated.",
    )
    parser.add_argument(
        "--cookie-file",
        action="append",
        default=[],
        metavar="FILE",
        help="Read cookies from a file containing cookie header syntax.",
    )
    parser.add_argument(
        "--header",
        action="append",
        default=[],
        metavar="NAME: VALUE",
        help="Add a custom HTTP header. Can be repeated, e.g. --header 'Authorization: Bearer ...'.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Delay in seconds between page fetches.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help=(
            "Skip matching pages and assets (e.g. '*/forum/*' or "
            "'/blog/drafts/*'). Can be repeated."
        ),
    )
    parser.add_argument(
        "--exclude-file",
        action="append",
        default=[],
        metavar="FILE",
        help="Read exclude glob patterns from a file, one per line ('#' comments allowed).",
    )
    parser.add_argument(
        "--max-asset-bytes",
        type=int,
        default=None,
        help=(
            "Skip assets larger than this many bytes. Session capture defaults to 25 MiB and "
            "skips assets without a declared size."
        ),
    )
    parser.add_argument(
        "--max-capture-bytes",
        type=int,
        default=DEFAULT_MAX_CAPTURE_BYTES,
        help="Maximum total bytes written by --capture-session, including pages and assets (default: 1 GiB).",
    )
    parser.add_argument(
        "--user-agent",
        default=None,
        help="Override the default browser-like User-Agent.",
    )
    parser.add_argument(
        "--respect-robots",
        action="store_true",
        help="Respect robots.txt for HTML page crawling.",
    )
    parser.add_argument(
        "--render-js",
        action="store_true",
        help="Render pages with Playwright before parsing. Requires the render extra.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Alias for --render-js. Uses headless Playwright rendering.",
    )
    parser.add_argument(
        "--capture-session",
        action="store_true",
        help=(
            "Record pages and static assets from an already-open Chrome session over CDP. "
            "Requires an interactive terminal. Commands: open <URL>, reload, snapshot, "
            "links, open-link <number>, checkpoint, help; q then Enter or Ctrl+C stops capture."
        ),
    )
    parser.add_argument(
        "--cdp-endpoint",
        default="http://127.0.0.1:9222",
        help="Loopback Chrome DevTools endpoint used by --capture-session.",
    )
    parser.add_argument(
        "--include-data-responses",
        action="store_true",
        help="Also save fetch/XHR responses, which may contain private account data.",
    )
    parser.add_argument(
        "--render-wait-until",
        choices=["commit", "domcontentloaded", "load", "networkidle"],
        default="networkidle",
        help="Playwright page.goto wait condition for --render-js.",
    )
    parser.add_argument(
        "--render-timeout-ms",
        type=int,
        default=30000,
        help="Playwright navigation timeout for --render-js.",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Use ETag/Last-Modified cache metadata to skip unchanged resources.",
    )
    parser.add_argument(
        "--cache-file",
        type=Path,
        default=None,
        help="Path to the update metadata cache. Defaults to DESTINATION/.website-downloader-cache.json.",
    )
    parser.add_argument(
        "--sitemap",
        nargs="?",
        const="auto",
        default=None,
        metavar="URL_OR_FILE",
        help="Seed the crawl from sitemap.xml. Omit the value to use /sitemap.xml.",
    )
    parser.add_argument(
        "--progress",
        action="store_true",
        help="Show a live Rich progress dashboard when the ux extra is installed.",
    )
    parser.add_argument(
        "--zip-output",
        type=Path,
        default=None,
        help="Write the finished mirror to a zip archive.",
    )
    parser.add_argument(
        "--warc-output",
        type=Path,
        default=None,
        help="Write downloaded resources to a simple WARC 1.1 response archive.",
    )
    parser.add_argument(
        "--verify-offline",
        type=Path,
        metavar="SITE",
        help="Test a full archive site directory without contacting the source",
    )
    parser.add_argument(
        "--viewport-width",
        type=int,
        choices=(390, 768, 1440),
        help="Full mode discovery viewport (default 1440)",
    )
    parser.add_argument(
        "--resume",
        type=Path,
        help="Previous full capture destination. Use a fresh output directory.",
    )
    parser.add_argument(
        "--mode",
        choices=("full", "standard", "static"),
        help="Full explores browser states in a private archive. Standard renders JS. Static uses HTTP.",
    )
    args = parser.parse_args(argv)
    if args.mode == "standard":
        args.render_js = True
    return args


def load_cookies(cookie_values: list[str], cookie_files: list[str]) -> dict[str, str]:
    cookie_dict: dict[str, str] = {}
    for cookie in cookie_values:
        cookie_dict.update(parse_cookie_header(cookie))

    for cookie_path in cookie_files:
        raw = Path(cookie_path).expanduser().read_text(encoding="utf-8").strip()
        cookie_dict.update(parse_cookie_header(raw))

    return cookie_dict


def load_headers(header_values: list[str]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for header in header_values:
        name, value = parse_header(header)
        headers[name] = value
    return headers


def load_exclude_patterns(patterns: list[str], pattern_files: list[str]) -> list[str]:
    combined = list(patterns)
    for pattern_path in pattern_files:
        raw = Path(pattern_path).expanduser().read_text(encoding="utf-8")
        for line in raw.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                combined.append(line)
    return combined


def load_start_urls(urls: list[str], url_file: str | None) -> list[str]:
    combined = list(urls)
    if url_file:
        raw = Path(url_file).expanduser().read_text(encoding="utf-8")
        for line in raw.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                combined.append(line)

    seen: set[str] = set()
    deduped: list[str] = []
    for url in combined:
        if url not in seen:
            seen.add(url)
            deduped.append(url)

    if not deduped:
        raise ValueError("At least one --url (or --url-file entry) is required")
    return deduped


def validate_args(args: argparse.Namespace) -> None:
    if args.viewport_width and args.mode != "full":
        raise ValueError("--viewport-width requires full mode")
    if args.resume:
        if args.mode != "full":
            raise ValueError("--resume requires full mode")
        if args.capture_session:
            raise ValueError(
                "Restart private sessions in a fresh destination to avoid mixing accounts"
            )
        _validate_private_capture_destination(args.resume)
    if args.mode == "static" and (args.render_js or args.headless or args.capture_session):
        raise ValueError("Static capture cannot use a browser")
    if args.mode == "full":
        if len(args.url or []) != 1 or args.url_file or not args.destination:
            raise ValueError("Full mode needs one URL and a private destination")
        if (
            args.cookie
            or args.header
            or args.cookie_file
            or args.update
            or args.sitemap
            or args.zip_output
            or args.warc_output
            or args.include_data_responses
            or args.max_depth is not None
            or args.respect_robots
        ):
            raise ValueError(
                "Unsupported full mode options. Use a signed-in session or the standard crawler."
            )
        validate_capture_url(args.url[0])
        _validate_private_capture_destination(Path(args.destination))
    if args.max_pages < 1:
        raise ValueError("--max-pages must be >= 1")
    if args.max_depth is not None and args.max_depth < 0:
        raise ValueError("--max-depth must be >= 0")
    if args.threads < 1:
        raise ValueError("--threads must be >= 1")
    if args.page_threads < 1:
        raise ValueError("--page-threads must be >= 1")
    if args.delay < 0:
        raise ValueError("--delay must be >= 0")
    if args.max_asset_bytes is not None and args.max_asset_bytes < 1:
        raise ValueError("--max-asset-bytes must be >= 1")
    if args.max_capture_bytes < 1:
        raise ValueError("--max-capture-bytes must be >= 1")
    if args.render_timeout_ms < 1:
        raise ValueError("--render-timeout-ms must be >= 1")
    if args.cache_file is not None and not args.update:
        raise ValueError("--cache-file requires --update")
    if args.include_data_responses and not args.capture_session:
        raise ValueError("--include-data-responses requires --capture-session")
    if (
        not args.capture_session
        and args.mode != "full"
        and args.max_capture_bytes != DEFAULT_MAX_CAPTURE_BYTES
    ):
        raise ValueError("--max-capture-bytes requires --capture-session")
    if args.capture_session:
        if len(args.url) != 1 or args.url_file:
            raise ValueError(
                "--capture-session requires exactly one --url and does not accept --url-file"
            )
        validate_capture_url(args.url[0])
        validate_cdp_endpoint(args.cdp_endpoint)
        if not args.destination:
            raise ValueError("--capture-session requires an explicit --destination")
        args.destination = str(Path(args.destination).expanduser())
        _validate_private_capture_destination(Path(args.destination))
        if args.cookie or args.cookie_file or args.header:
            raise ValueError(
                "Use the signed-in Chrome profile with --capture-session instead of passing cookies or headers"
            )
        if args.render_js or args.headless:
            raise ValueError(
                "--capture-session already uses the visible browser and cannot combine with --render-js"
            )
        if args.update or args.cache_file or args.sitemap or args.zip_output or args.warc_output:
            raise ValueError(
                "--capture-session cannot combine with crawl cache, sitemap, zip, or WARC options"
            )


def _find_git_root(start: Path) -> Path | None:
    start = start.resolve()
    if start.is_file():
        start = start.parent
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate.resolve()
    return None


def _is_link_or_junction(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", lambda: False)
    return path.is_symlink() or is_junction()


def _validate_private_capture_destination(
    destination: Path,
    repository_root: Path | None = None,
) -> None:
    destination = destination.expanduser()
    repo_root = (
        repository_root.resolve()
        if repository_root is not None
        else _find_git_root(Path.cwd()) or _find_git_root(Path(__file__).resolve().parent)
    )
    if repo_root is None:
        raise ValueError("Run authenticated capture from a repository checkout")

    candidate_paths = (destination.absolute(), destination.resolve())

    mirror_roots = (
        repo_root / "mirrors",
        repo_root / "website-downloader-webui" / "mirrors",
        repo_root / "legacy" / "mirrors",
        repo_root / "legacy" / "website-downloader-webui" / "mirrors",
    )
    for mirror_root in mirror_roots:
        protected_paths = (mirror_root.absolute(), mirror_root.resolve())
        for candidate in candidate_paths:
            if any(
                candidate == protected or protected in candidate.parents
                for protected in protected_paths
            ):
                raise ValueError(
                    "Authenticated captures cannot be saved under a WebUI mirrors directory; "
                    "use the ignored .site-mirror-captures directory"
                )

    private_root = repo_root / ".site-mirror-captures"
    if _is_link_or_junction(private_root):
        raise ValueError(
            ".site-mirror-captures must be a real directory, not a symbolic link or junction"
        )
    real_private_root = private_root.resolve()
    if real_private_root != private_root.absolute():
        raise ValueError(".site-mirror-captures must not resolve outside its repository path")

    candidate_paths = (destination.absolute(), destination.resolve())
    lexical_inside_private_root = private_root in candidate_paths[0].parents
    resolved_inside_private_root = real_private_root in candidate_paths[1].parents
    inside_private_root = lexical_inside_private_root and resolved_inside_private_root
    if not inside_private_root:
        raise ValueError(
            "Authenticated captures must be saved under the ignored .site-mirror-captures directory"
        )
    try:
        ignore_check = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "check-ignore",
                "--quiet",
                str(candidate_paths[1]),
            ],
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise ValueError(
            "Could not verify that the authenticated capture destination is ignored by Git"
        ) from exc
    if ignore_check.returncode != 0:
        raise ValueError(
            "Authenticated capture destination is not ignored by Git; use .site-mirror-captures"
        )


def record_session(
    args: argparse.Namespace,
    start_url: str,
    exclude_patterns: list[str] | None = None,
) -> int:
    if not sys.stdin.isatty():
        log.error(
            "--capture-session requires an interactive terminal for checkpoint and stop controls. "
            "Run it in a terminal with stdin attached."
        )
        return 2

    _validate_private_capture_destination(Path(args.destination))

    stop_event = threading.Event()
    checkpoint_event = threading.Event()
    command_queue: queue.Queue[str] = queue.Queue()

    def read_commands() -> None:
        while not stop_event.is_set():
            line = sys.stdin.readline()
            if not line:
                log.warning("Capture input closed. Stopping the session recorder.")
                stop_event.set()
                return
            command = line.strip()
            normalized_command = command.casefold()
            if normalized_command in {"q", "quit", "exit"}:
                stop_event.set()
                return
            if not command:
                checkpoint_event.set()
            else:
                command_queue.put(command)

    external_domains = normalize_external_domains(args.external_domains)
    recorder = CDPSessionRecorder(
        start_url=start_url,
        destination=make_root(start_url, args.destination),
        cdp_endpoint=args.cdp_endpoint,
        download_external_assets=args.download_external_assets or args.external_domains is not None,
        external_domains=external_domains,
        include_data_responses=args.include_data_responses,
        max_asset_bytes=args.max_asset_bytes,
        max_capture_bytes=args.max_capture_bytes,
        exclude_patterns=exclude_patterns,
    )
    input_thread = threading.Thread(target=read_commands, name="capture-stop-input", daemon=True)
    input_thread.start()

    interrupted = False
    try:
        stats = recorder.record(
            stop_event.is_set,
            checkpoint_event,
            command_queue,
        )
    except KeyboardInterrupt:
        interrupted = True
        stop_event.set()
        stats = recorder.stats
    except Exception as exc:
        log.error(
            "Session capture failed (%s). Check the Chrome connection and destination permissions.",
            type(exc).__name__,
        )
        return 1
    finally:
        stop_event.set()

    log.info(
        "Session capture finished. Saved %s URL(s), %s checkpoint(s), and %s asset(s); wrote %s bytes total. Skipped %s page snapshot(s) and %s unsupported, partial, oversized, compressed, unknown-size, or over-limit asset(s).",
        stats.pages_saved,
        stats.pages_checkpointed,
        stats.assets_saved,
        stats.bytes_saved,
        stats.pages_skipped,
        stats.assets_skipped,
    )
    print(f"Capture output directory: {recorder.destination}")
    if interrupted:
        log.info("Capture stopped by Ctrl+C.")
    return 0


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = parse_args(argv)
    try:
        if args.verify_offline:
            from .full import preview_helper
            from .offline_check import verify

            if args.url or args.capture_session or args.mode or args.destination:
                raise ValueError("Use --verify-offline separately from capture")
            try:
                issues = verify(args.verify_offline, preview_helper())
            except Exception as exc:
                log.error("Offline check failed (%s)", type(exc).__name__)
                return 1
            for issue in issues:
                print(issue)
            print(f"Offline replay issues: {len(issues)}")
            return 3 if issues else 0
        validate_args(args)
        start_urls = load_start_urls(args.url, args.url_file)
        if args.mode == "full":
            from .full import run

            try:
                return run(
                    args, start_urls[0], load_exclude_patterns(args.exclude, args.exclude_file)
                )
            except Exception as exc:
                log.error(
                    "Full capture failed (%s). Check browser, scope and private destination.",
                    type(exc).__name__,
                )
                return 1
        if args.capture_session:
            exclude_patterns = load_exclude_patterns(args.exclude, args.exclude_file)
            return record_session(args, start_urls[0], exclude_patterns)
        cookies = load_cookies(args.cookie, args.cookie_file)
        headers = load_headers(args.header)
        exclude_patterns = load_exclude_patterns(args.exclude, args.exclude_file)
    except (OSError, ValueError) as exc:
        log.error("%s", exc)
        return 2

    download_external_assets = args.download_external_assets or args.external_domains is not None
    render_js = args.render_js or args.headless
    options = CrawlOptions(
        start_url=start_urls[0],
        extra_start_urls=start_urls[1:],
        root=make_root(start_urls[0], args.destination),
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        threads=args.threads,
        page_threads=args.page_threads,
        download_external_assets=download_external_assets,
        external_domains=normalize_external_domains(args.external_domains),
        exclude_patterns=exclude_patterns or None,
        cookies=cookies,
        headers=headers,
        delay=args.delay,
        max_asset_bytes=args.max_asset_bytes,
        user_agent=args.user_agent,
        respect_robots=args.respect_robots,
        render_js=render_js,
        render_wait_until=args.render_wait_until,
        render_timeout_ms=args.render_timeout_ms,
        update=args.update,
        cache_file=args.cache_file,
        sitemap=args.sitemap,
        progress=args.progress,
        zip_output=args.zip_output,
        warc_output=args.warc_output,
    )
    crawl_site(options)
    return 0
