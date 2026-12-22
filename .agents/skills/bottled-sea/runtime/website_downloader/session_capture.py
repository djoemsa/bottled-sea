from __future__ import annotations

import csv
import fnmatch
import hashlib
import ipaddress
import json
import logging
import os
import re
import selectors
import socket
import subprocess
import sys
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from queue import Empty
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.sax.saxutils import quoteattr

from bs4 import BeautifulSoup

from .paths import (
    cdn_local_path,
    create_dir,
    rel_url,
    to_local_asset_path,
    to_local_path,
)
from .rewrite import rewrite_links
from .urltools import (
    canonical_netloc,
    canonicalize_url,
    is_allowed_external,
    is_blacklisted,
)

log = logging.getLogger(__name__)

_STATIC_RESOURCE_TYPES = {
    "stylesheet",
    "script",
    "image",
    "media",
    "font",
    "manifest",
    "texttrack",
}
_DATA_RESOURCE_TYPES = {"fetch", "xhr"}
_DATA_EXTENSIONS = {".json", ".map"}
_SNAPSHOT_SETTLE_SECONDS = 1.0
_DEFAULT_MAX_ASSET_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_CAPTURE_BYTES = 1024 * 1024 * 1024
_MAX_HTML_CHARS = 20_000_000
_MAX_CDP_DISCOVERY_BYTES = 32_768
_MAX_CDP_HEADER_BYTES = 32_768
_CONSOLE_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
_REFRESH_URL = re.compile(
    r"(?:^|;)\s*url\s*=\s*['\"]?([^'\"]+?)['\"]?\s*$", re.IGNORECASE
)


@dataclass
class SessionCaptureStats:
    pages_saved: int = 0
    pages_checkpointed: int = 0
    pages_skipped: int = 0
    assets_saved: int = 0
    assets_skipped: int = 0
    bytes_saved: int = 0


def validate_cdp_endpoint(endpoint: str) -> str:
    parsed = urlparse(endpoint)
    if (
        parsed.scheme != "http"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "CDP endpoint must be a plain loopback HTTP URL, such as http://127.0.0.1:9222"
        )

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("CDP endpoint must include a valid port") from exc

    hostname = parsed.hostname.lower()
    if not _is_loopback_host(hostname):
        raise ValueError("CDP endpoint must use localhost or a loopback IP address")
    if port is None or not 1 <= port <= 65535:
        raise ValueError("CDP endpoint must include a valid port")
    return endpoint.rstrip("/")


def validate_capture_url(url: str) -> str:
    if any(character.isspace() for character in url):
        raise ValueError("Session capture URL must not contain whitespace")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Session capture URL must be an absolute HTTP or HTTPS URL")
    if parsed.username or parsed.password:
        raise ValueError("Session capture URL must not contain credentials")
    return canonicalize_url(url)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def _is_loopback_host(hostname: str) -> bool:
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        if hostname.lower() != "localhost":
            return False
        try:
            addresses = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
        except OSError:
            return False
        return bool(addresses) and all(
            ipaddress.ip_address(address[4][0]).is_loopback for address in addresses
        )


def validate_cdp_websocket_url(websocket_url: str, cdp_endpoint: str) -> str:
    parsed = urlparse(websocket_url)
    endpoint_port = urlparse(cdp_endpoint).port
    try:
        websocket_port = parsed.port
    except ValueError as exc:
        raise ValueError("Chrome returned an invalid CDP WebSocket port") from exc

    browser_path = "/devtools/browser/"
    if (
        parsed.scheme != "ws"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or not parsed.path.startswith(browser_path)
        or not parsed.path.removeprefix(browser_path)
        or not _is_loopback_host(parsed.hostname)
        or websocket_port != endpoint_port
    ):
        raise ValueError(
            "Chrome returned a CDP WebSocket URL outside the local debugging endpoint"
        )
    return websocket_url


def discover_cdp_websocket_url(cdp_endpoint: str, timeout: float = 5.0) -> str:
    endpoint = validate_cdp_endpoint(cdp_endpoint)
    request = Request(
        f"{endpoint}/json/version", headers={"Accept": "application/json"}
    )
    opener = build_opener(ProxyHandler({}), _NoRedirectHandler())
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise ValueError("Chrome CDP discovery did not return HTTP 200")
            payload = response.read(_MAX_CDP_DISCOVERY_BYTES + 1)
    except Exception as exc:
        raise ValueError(
            "Could not safely discover the local Chrome CDP endpoint"
        ) from exc

    if len(payload) > _MAX_CDP_DISCOVERY_BYTES:
        raise ValueError("Chrome CDP discovery response was unexpectedly large")
    try:
        metadata = json.loads(payload)
        websocket_url = metadata["webSocketDebuggerUrl"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(
            "Chrome CDP discovery did not include a WebSocket endpoint"
        ) from exc
    if not isinstance(websocket_url, str):
        raise ValueError("Chrome CDP discovery returned an invalid WebSocket endpoint")
    return validate_cdp_websocket_url(websocket_url, endpoint)


class _NoRedirectWebSocketProxy:
    """Pin a CDP WebSocket to its HTTP-discovered loopback host and port."""

    def __init__(self, cdp_endpoint: str, websocket_url: str) -> None:
        self.cdp_endpoint = cdp_endpoint
        endpoint = urlparse(cdp_endpoint)
        websocket = urlparse(validate_cdp_websocket_url(websocket_url, cdp_endpoint))
        self.target_host = endpoint.hostname
        self.target_port = endpoint.port
        self.target_path = websocket.path
        self._listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(1)
        self._listener.settimeout(0.5)
        self._port = self._listener.getsockname()[1]
        self._closed = threading.Event()
        self._thread = threading.Thread(
            target=self._serve, name="cdp-no-redirect-proxy", daemon=True
        )

    def start(self) -> str:
        self._thread.start()
        return f"ws://127.0.0.1:{self._port}{self.target_path}"

    def close(self) -> None:
        self._closed.set()
        with suppress(OSError):
            self._listener.close()
        self._thread.join(timeout=5)

    @staticmethod
    def _read_headers(connection: socket.socket) -> tuple[bytes, bytes]:
        payload = bytearray()
        while b"\r\n\r\n" not in payload:
            chunk = connection.recv(4096)
            if not chunk:
                raise ConnectionError("CDP WebSocket closed during its handshake")
            payload.extend(chunk)
            if len(payload) > _MAX_CDP_HEADER_BYTES:
                raise ValueError(
                    "CDP WebSocket handshake headers were unexpectedly large"
                )
        end = payload.index(b"\r\n\r\n") + 4
        return bytes(payload[:end]), bytes(payload[end:])

    def _serve(self) -> None:
        client = None
        upstream = None
        try:
            while not self._closed.is_set():
                try:
                    client, address = self._listener.accept()
                    break
                except TimeoutError:
                    continue
                except OSError:
                    return
            if client is None or not ipaddress.ip_address(address[0]).is_loopback:
                return

            client.settimeout(5)
            request, client_remainder = self._read_headers(client)
            request_text = request.decode("iso-8859-1")
            lines = request_text.split("\r\n")
            if not lines[0].startswith(f"GET {self.target_path} "):
                client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
                return
            target_authority = urlparse(self.cdp_endpoint).netloc
            forwarded_lines = [
                (
                    f"Host: {target_authority}"
                    if line.lower().startswith("host:")
                    else line
                )
                for line in lines
            ]
            upstream = socket.create_connection(
                (self.target_host, self.target_port), timeout=5
            )
            upstream.settimeout(5)
            upstream.sendall(
                "\r\n".join(forwarded_lines).encode("iso-8859-1") + client_remainder
            )
            response, upstream_remainder = self._read_headers(upstream)
            status_parts = response.split(b"\r\n", 1)[0].split(b" ", 2)
            if len(status_parts) < 2 or status_parts[1] != b"101":
                client.sendall(
                    b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n"
                )
                return
            client.sendall(response + upstream_remainder)
            client.setblocking(False)
            upstream.setblocking(False)
            with selectors.DefaultSelector() as selector:
                selector.register(client, selectors.EVENT_READ, upstream)
                selector.register(upstream, selectors.EVENT_READ, client)
                while not self._closed.is_set():
                    for key, _ in selector.select(timeout=0.5):
                        data = key.fileobj.recv(65_536)
                        if not data:
                            return
                        key.data.sendall(data)
        except (ConnectionError, OSError, TimeoutError, ValueError):
            if client is not None:
                with suppress(OSError):
                    client.sendall(
                        b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n"
                    )
        finally:
            if client is not None:
                with suppress(OSError):
                    client.close()
            if upstream is not None:
                with suppress(OSError):
                    upstream.close()


def _origin(url: str) -> tuple[str, str] | None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    return parsed.scheme.lower(), canonical_netloc(parsed)


def _canonicalize_page_url(url: str) -> str:
    canonical = canonicalize_url(url)
    return urlparse(canonical)._replace(fragment=urlparse(url).fragment).geturl()


def _javascript_glob_regexes(patterns: list[str] | None) -> list[str]:
    """Translate Python fnmatch patterns into equivalent JavaScript regexes."""
    regexes = []
    for pattern in patterns or []:
        translated = fnmatch.translate(pattern)
        if not translated.startswith("(?s:") or not translated.endswith(r")\Z"):
            raise ValueError(
                "Could not translate an exclude pattern for browser-side filtering"
            )
        body = translated[4:-3].replace("(?>", "(?:")
        regexes.append(f"^{body}$")
    return regexes


def _static_content_type_matches(resource_type: str, content_type: str) -> bool:
    if resource_type == "stylesheet":
        return content_type == "text/css"
    if resource_type == "script":
        return content_type in {
            "application/ecmascript",
            "application/javascript",
            "application/x-javascript",
            "text/ecmascript",
            "text/javascript",
        }
    if resource_type == "image":
        return content_type.startswith("image/")
    if resource_type == "font":
        return content_type.startswith("font/") or content_type in {
            "application/font-woff",
            "application/font-woff2",
            "application/vnd.ms-fontobject",
            "application/x-font-opentype",
            "application/x-font-ttf",
        }
    if resource_type == "media":
        return content_type.startswith(("audio/", "video/")) or content_type in {
            "application/ogg",
        }
    if resource_type == "manifest":
        return content_type == "application/manifest+json"
    if resource_type == "texttrack":
        return content_type == "text/vtt"
    return False


def _prepare_capture_destination(destination: Path) -> Path:
    destination = destination.expanduser().absolute()
    private_root = next(
        (
            candidate
            for candidate in (destination, *destination.parents)
            if candidate.name.casefold() == ".site-mirror-captures"
        ),
        None,
    )
    if private_root is None:
        raise ValueError(
            "Authenticated capture destination must be under .site-mirror-captures"
        )
    if private_root == destination:
        raise ValueError(
            "Capture destination must be a subdirectory of .site-mirror-captures"
        )
    if _is_link_or_junction(private_root) or private_root.resolve() != private_root:
        raise ValueError(".site-mirror-captures must be a real directory")
    if private_root.exists() and not private_root.is_dir():
        raise ValueError(".site-mirror-captures must be a real directory")
    relative_destination = destination.relative_to(private_root)
    resolved_private_root = private_root.resolve()
    resolved_destination = destination.resolve()
    if (
        resolved_destination != resolved_private_root
        and resolved_private_root not in resolved_destination.parents
    ):
        raise ValueError("Capture destination must remain inside .site-mirror-captures")
    current = private_root
    for part in relative_destination.parts:
        current /= part
        if _is_link_or_junction(current):
            raise ValueError(
                "Capture destination must not traverse symbolic links or junctions"
            )
        if current.exists() and not current.is_dir():
            raise ValueError("Capture destination parents must be directories")

    repository_root = private_root.parent
    if not (repository_root / ".git").exists():
        raise ValueError(
            "Authenticated capture requires .site-mirror-captures in a Git checkout"
        )
    try:
        ignore_check = subprocess.run(
            [
                "git",
                "-C",
                str(repository_root),
                "check-ignore",
                "--quiet",
                str(destination),
            ],
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise ValueError(
            "Could not verify that the capture destination is ignored by Git"
        ) from exc
    if ignore_check.returncode != 0:
        raise ValueError("Authenticated capture destination must be ignored by Git")

    if _is_link_or_junction(destination):
        raise ValueError("Capture destination must not be a symbolic link or junction")
    if destination.exists() and (
        not destination.is_dir() or next(destination.iterdir(), None) is not None
    ):
        raise ValueError(
            "Capture destination must be a new or empty directory to prevent overwriting existing files"
        )

    if private_root is not None and private_root != destination:
        private_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        resolved_private_root = private_root.resolve(strict=True)
        if resolved_private_root != private_root:
            raise ValueError(
                ".site-mirror-captures must not resolve outside its directory"
            )
        _restrict_capture_directory(resolved_private_root)

    if not destination.exists():
        destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    resolved = destination.resolve(strict=True)
    if private_root is not None:
        resolved_private_root = private_root.resolve(strict=True)
        if (
            resolved != resolved_private_root
            and resolved_private_root not in resolved.parents
        ):
            raise ValueError(
                "Capture destination must remain inside .site-mirror-captures"
            )
    _restrict_capture_directory(resolved)
    return resolved


def _restrict_capture_directory(directory: Path) -> None:
    if os.name == "nt":
        try:
            user_sid = _windows_current_user_sid()
            reset = subprocess.run(
                ["icacls", str(directory), "/reset"],
                capture_output=True,
                check=False,
            )
            restrict = subprocess.run(
                [
                    "icacls",
                    str(directory),
                    "/inheritance:r",
                    "/grant:r",
                    f"*{user_sid}:(OI)(CI)F",
                ],
                capture_output=True,
                check=False,
            )
        except OSError as exc:
            raise ValueError(
                "Could not restrict access to the authenticated capture destination"
            ) from exc
        if reset.returncode != 0 or restrict.returncode != 0:
            raise ValueError(
                "Could not restrict access to the authenticated capture destination"
            )
    else:
        directory.chmod(0o700)


def _is_link_or_junction(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", lambda: False)
    return path.is_symlink() or is_junction()


def _windows_current_user_sid() -> str:
    try:
        result = subprocess.run(
            ["whoami", "/user", "/fo", "csv", "/nh"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise ValueError(
            "Could not identify the current Windows user for capture permissions"
        ) from exc
    if result.returncode != 0:
        raise ValueError(
            "Could not identify the current Windows user for capture permissions"
        )
    for row in csv.reader(result.stdout.splitlines()):
        if len(row) >= 2 and re.fullmatch(r"S-\d+(?:-\d+)+", row[1]):
            return row[1]
    raise ValueError(
        "Could not identify the current Windows user for capture permissions"
    )


def _page_output_path(url: str, destination: Path) -> Path:
    parsed = urlparse(url)
    route = parsed.fragment[1:] if parsed.fragment.startswith("!") else parsed.fragment
    path = to_local_path(parsed._replace(fragment=""), destination)
    if route.startswith("/"):
        digest = hashlib.sha256(
            f"{parsed.query}\0{parsed.fragment}".encode()
        ).hexdigest()
        path = path.with_name(f"{path.stem}-hash-{digest[:32]}{path.suffix}")
    return path


def _is_capture_url_excluded(url: str, patterns: list[str] | None) -> bool:
    if is_blacklisted(url, patterns):
        return True
    fragment = urlparse(url).fragment
    if fragment.startswith("!/"):
        fragment = fragment[1:]
    if fragment.startswith("/"):
        return is_blacklisted(fragment, patterns)
    return False


def _hash_router_link_targets(
    soup: BeautifulSoup,
    page_url: str,
    exclude_patterns: list[str] | None,
) -> dict[int, str]:
    targets: dict[int, str] = {}
    for anchor in soup.find_all("a", href=True):
        original = str(anchor.get("href", "")).strip()
        try:
            target = _canonicalize_page_url(urljoin(page_url, original))
        except ValueError:
            continue
        fragment = urlparse(target).fragment
        if (
            _origin(target) == _origin(page_url)
            and (fragment.startswith("/") or fragment.startswith("!/"))
            and not _is_capture_url_excluded(target, exclude_patterns)
        ):
            targets[id(anchor)] = target
    return targets


def _rewrite_hash_router_links(
    soup: BeautifulSoup,
    page_url: str,
    destination: Path,
    targets: dict[int, str],
) -> None:
    page_directory = _page_output_path(page_url, destination).parent
    for anchor in soup.find_all("a", href=True):
        target = targets.get(id(anchor))
        if target is None:
            continue
        fragment = urlparse(target).fragment
        target_path = _page_output_path(target, destination)
        local_target = rel_url(target_path, page_directory)
        anchor["href"] = f"{local_target}#{fragment}"


def _clean_console_text(value: str, max_chars: int) -> str:
    without_controls = _CONSOLE_CONTROL_CHARS.sub("", value)
    return " ".join(without_controls.split())[:max_chars]


class CDPSessionRecorder:
    """Capture a visible Chromium session without taking ownership of its browser."""

    def __init__(
        self,
        *,
        start_url: str,
        destination: Path,
        cdp_endpoint: str = "http://127.0.0.1:9222",
        download_external_assets: bool = False,
        external_domains: set[str] | None = None,
        include_data_responses: bool = False,
        max_asset_bytes: int | None = None,
        max_capture_bytes: int = DEFAULT_MAX_CAPTURE_BYTES,
        exclude_patterns: list[str] | None = None,
        snapshot_interval: float = 2.0,
    ) -> None:
        self.start_url = validate_capture_url(start_url)
        self.destination = destination
        self.cdp_endpoint = validate_cdp_endpoint(cdp_endpoint)
        self.start_origin = _origin(self.start_url)
        self.download_external_assets = download_external_assets
        self.external_domains = external_domains
        self.include_data_responses = include_data_responses
        self.max_asset_bytes = (
            max_asset_bytes if max_asset_bytes is not None else _DEFAULT_MAX_ASSET_BYTES
        )
        if max_capture_bytes < 1:
            raise ValueError("Maximum capture size must be at least one byte")
        self.max_capture_bytes = max_capture_bytes
        self.exclude_patterns = exclude_patterns
        self._exclude_regexes = _javascript_glob_regexes(exclude_patterns)
        self._exclude_case_insensitive = os.path.normcase("A") == "a"
        self.snapshot_interval = max(snapshot_interval, _SNAPSHOT_SETTLE_SECONDS)
        self.stats = SessionCaptureStats()
        self._playwright = None
        self._browser = None
        self._context = None
        self._cdp_proxy = None
        self._tracked_pages: set[object] = set()
        self._page_urls: dict[object, str] = {}
        self._next_snapshot_at: dict[object, float] = {}
        self._authorized_requests: dict[int, tuple[object, tuple[str, ...]]] = {}
        self._snapshot_hashes: dict[str, str] = {}
        self._saved_assets: set[str] = set()
        self._file_sizes: dict[Path, int] = {}
        self._inspected_links: dict[object, list[str]] = {}

    def record(
        self,
        stop_requested,
        snapshot_requested=None,
        command_queue=None,
    ) -> SessionCaptureStats:
        self.destination = _prepare_capture_destination(self.destination)
        self._connect()
        try:
            log.info(
                "Recording the attached browser session. Commands: open <URL>, reload, snapshot, links, open-link <number>, checkpoint, help; q stops capture."
            )
            while not stop_requested():
                if command_queue is not None:
                    while True:
                        try:
                            command = command_queue.get_nowait()
                        except Empty:
                            break
                        self._handle_command(command)

                if snapshot_requested is not None and snapshot_requested.is_set():
                    snapshot_requested.clear()
                    previous_checkpoints = self.stats.pages_checkpointed
                    self._save_current_pages(checkpoint=True)
                    checkpoint_count = (
                        self.stats.pages_checkpointed - previous_checkpoints
                    )
                    log.info(
                        "Saved a checkpoint for %s page state(s).", checkpoint_count
                    )

                if not self._browser_connected():
                    log.info(
                        "The attached Chrome browser disconnected. Ending capture."
                    )
                    break

                pages = self._pages()
                now = time.monotonic()
                for page in pages:
                    self._poll_page(page, now)

                active_page = next(
                    (page for page in pages if not page.is_closed()), None
                )
                if active_page is None:
                    time.sleep(0.1)
                else:
                    active_page.wait_for_timeout(100)

            self._save_current_pages()
        except KeyboardInterrupt:
            self._save_current_pages()
            raise
        finally:
            self._disconnect()
        return self.stats

    def _command_page(self):
        return next(
            (
                page
                for page in self._pages()
                if not page.is_closed()
                and _origin(page.url) == self.start_origin
                and not _is_capture_url_excluded(
                    _canonicalize_page_url(page.url), self.exclude_patterns
                )
            ),
            None,
        )

    def _handle_command(self, command: str) -> None:
        parts = command.strip().split(maxsplit=1)
        if not parts:
            return
        action = parts[0].casefold()
        argument = parts[1] if len(parts) == 2 else ""
        if action in {"help", "?"}:
            print(
                "Capture commands: open <same-origin URL>, snapshot, links, open-link <number>, reload, checkpoint, q"
            )
            return
        if action == "checkpoint":
            previous = self.stats.pages_checkpointed
            self._save_current_pages(checkpoint=True)
            log.info(
                "Saved a checkpoint for %s page state(s).",
                self.stats.pages_checkpointed - previous,
            )
            return
        page = self._command_page()
        if page is None:
            log.warning("No in-scope page is available for that capture command.")
            return
        if action == "open":
            if not argument:
                log.warning("Use: open <same-origin URL or path>")
                return
            raw_candidate = urljoin(page.url, argument)
        elif action == "open-link":
            try:
                link_index = int(argument)
            except ValueError:
                log.warning(
                    "Use: open-link <number from the latest links or snapshot command>"
                )
                return
            links = self._inspected_links.get(page, [])
            if not 1 <= link_index <= len(links):
                log.warning(
                    "That link number is not available; run links or snapshot first."
                )
                return
            raw_candidate = links[link_index - 1]
        else:
            raw_candidate = None

        if raw_candidate is not None:
            try:
                candidate = validate_capture_url(raw_candidate)
                candidate = (
                    urlparse(candidate)
                    ._replace(fragment=urlparse(raw_candidate).fragment)
                    .geturl()
                )
            except ValueError:
                log.warning("That is not a valid HTTP or HTTPS page URL.")
                return
            if _origin(candidate) != self.start_origin:
                log.warning("Capture navigation is limited to the target site origin.")
                return
            if _is_capture_url_excluded(candidate, self.exclude_patterns):
                log.warning("That page matches an exclude rule and was not opened.")
                return
            self._inspected_links.pop(page, None)
            try:
                self._navigate_in_scope(
                    page,
                    lambda: page.goto(
                        candidate, wait_until="domcontentloaded", timeout=15_000
                    ),
                )
            except Exception:
                log.warning("The page could not be opened in the capture session.")
                return
            if _origin(page.url) != self.start_origin:
                log.warning(
                    "The site redirected outside the target origin; its page content was not captured."
                )
                return
            log.info("Opened the requested same-origin route.")
            return
        if action == "reload":
            self._inspected_links.pop(page, None)
            try:
                self._navigate_in_scope(
                    page,
                    lambda: page.reload(wait_until="domcontentloaded", timeout=15_000),
                )
            except Exception:
                log.warning("The current page could not be reloaded.")
                return
            log.info("Reloaded the current page.")
            return
        if action in {"snapshot", "links"}:
            summary = self._inspect_page(page, only_links=action == "links")
            if summary is None:
                log.warning("The current page is outside the allowed capture scope.")
                return
            print(summary, file=sys.stdout)
            return
        log.warning("Unknown capture command. Type help to see available commands.")

    def _navigate_in_scope(self, page, navigate) -> None:
        def guard_navigation(route) -> None:
            request = route.request
            if request.is_navigation_request():
                try:
                    is_main_frame = request.frame == page.main_frame
                    in_scope = _origin(request.url) == self.start_origin
                except Exception:
                    is_main_frame = True
                    in_scope = False
                if is_main_frame and not in_scope:
                    route.abort()
                    return
            route.continue_()

        cdp_session = page.context.new_cdp_session(page)
        try:
            cdp_session.send("Page.enable")
            frame_tree = cdp_session.send("Page.getFrameTree")
            main_frame_id = frame_tree["frameTree"]["frame"]["id"]

            def guard_redirect(event) -> None:
                request_id = event["requestId"]
                request = event.get("request", {})
                headers = event.get("responseHeaders", [])
                locations = [
                    header.get("value", "")
                    for header in headers
                    if header.get("name", "").casefold() == "location"
                ]
                refreshes = [
                    header.get("value", "")
                    for header in headers
                    if header.get("name", "").casefold() == "refresh"
                ]
                response_url = request.get("url", "")
                cross_origin_location = any(
                    not location
                    or _origin(urljoin(response_url, location)) != self.start_origin
                    for location in locations
                )
                cross_origin_refresh = False
                for refresh in refreshes:
                    match = _REFRESH_URL.search(refresh)
                    if (
                        match is None
                        or _origin(urljoin(response_url, match.group(1)))
                        != self.start_origin
                    ):
                        cross_origin_refresh = True
                        break
                is_main_document = event.get("frameId") == main_frame_id
                is_redirect_response = event.get("responseStatusCode", 0) in range(
                    300, 400
                )
                if is_main_document and (
                    (is_redirect_response and cross_origin_location)
                    or cross_origin_refresh
                ):
                    cdp_session.send(
                        "Fetch.failRequest",
                        {"requestId": request_id, "errorReason": "Aborted"},
                    )
                    return
                cdp_session.send("Fetch.continueRequest", {"requestId": request_id})

            cdp_session.on("Fetch.requestPaused", guard_redirect)
            cdp_session.send(
                "Fetch.enable",
                {
                    "patterns": [
                        {
                            "urlPattern": "*",
                            "resourceType": "Document",
                            "requestStage": "Response",
                        }
                    ]
                },
            )
        except Exception as exc:
            with suppress(Exception):
                cdp_session.detach()
            raise RuntimeError(
                "Could not enable the same-origin navigation guard"
            ) from exc

        try:
            page.route("**/*", guard_navigation)
            navigate()
        finally:
            with suppress(Exception):
                page.unroute("**/*", guard_navigation)
            with suppress(Exception):
                cdp_session.send("Fetch.disable")
            with suppress(Exception):
                cdp_session.detach()

    def _inspect_page(self, page, *, only_links: bool = False) -> str | None:
        try:
            data = page.evaluate(
                """([targetOrigin, excludeRegexes, caseInsensitive, onlyLinks]) => {
                    const current = new URL(window.location.href);
                    const excluded = value => {
                        const target = new URL(value, current.href);
                        const values = [target.href, target.pathname || "/"];
                        const route = target.hash.startsWith("#!/")
                            ? target.hash.slice(2)
                            : target.hash.startsWith("#/") ? target.hash.slice(1) : null;
                        if (route) values.push(route.split("?", 1)[0]);
                        return values.some(candidate => excludeRegexes.some(source =>
                            new RegExp(source, caseInsensitive ? "si" : "s").test(candidate)
                        ));
                    };
                    if (current.origin !== targetOrigin || excluded(current.href)) return null;
                    const links = [...document.querySelectorAll("a[href]")]
                        .map(anchor => {
                            const target = new URL(anchor.href, current.href);
                            const text = (anchor.innerText || anchor.getAttribute("aria-label") || "")
                                .replace(/\\s+/g, " ").trim().slice(0, 120);
                            return {text, url: target.href, origin: target.origin};
                        })
                        .filter(link => link.origin === targetOrigin && !excluded(link.url))
                        .slice(0, 40)
                        .map(({text, url}) => ({text, url}));
                    if (onlyLinks) return {links};
                    const headings = [...document.querySelectorAll("h1,h2,h3")]
                        .map(node => (node.innerText || "").replace(/\\s+/g, " ").trim().slice(0, 160))
                        .filter(Boolean).slice(0, 20);
                    return {title: document.title.slice(0, 160), headings, links};
                }""",
                [
                    f"{self.start_origin[0]}://{self.start_origin[1]}",
                    self._exclude_regexes,
                    self._exclude_case_insensitive,
                    only_links,
                ],
            )
        except Exception:
            return None
        if not isinstance(data, dict):
            return None
        safe_links = []
        for link in data.get("links", []):
            if not isinstance(link, dict):
                continue
            url = link.get("url")
            if (
                isinstance(url, str)
                and _origin(url) == self.start_origin
                and not _is_capture_url_excluded(url, self.exclude_patterns)
            ):
                safe_links.append((link.get("text", ""), url))
        self._inspected_links[page] = [url for _, url in safe_links]
        lines = ["Current in-scope page"]
        if not only_links:
            title = data.get("title")
            if isinstance(title, str) and title:
                lines.append(f"Title: {_clean_console_text(title, 160)}")
            for heading in data.get("headings", []):
                if isinstance(heading, str) and heading:
                    lines.append(f"Heading: {_clean_console_text(heading, 160)}")
        for index, (text, _url) in enumerate(safe_links, start=1):
            label = (
                _clean_console_text(text, 120)
                if isinstance(text, str) and text
                else "[no label]"
            )
            lines.append(f"Link {index}: {label} (use open-link {index})")
        if not safe_links:
            lines.append("No same-origin links were found.")
        return "\n".join(lines)

    def _browser_connected(self) -> bool:
        if self._browser is None:
            return False
        try:
            return self._browser.is_connected()
        except Exception:
            return False

    def _connect(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Session capture needs the optional Playwright extra. "
                "Install it with: pip install -e .[render]"
            ) from exc

        self._playwright = sync_playwright().start()
        try:
            websocket_url = discover_cdp_websocket_url(self.cdp_endpoint)
            self._cdp_proxy = _NoRedirectWebSocketProxy(
                self.cdp_endpoint, websocket_url
            )
            self._browser = self._playwright.chromium.connect_over_cdp(
                self._cdp_proxy.start(),
                timeout=5000,
                no_defaults=True,
            )
            contexts = self._browser.contexts
            if not contexts:
                raise RuntimeError("The connected browser has no available context")
            self._context = contexts[0]
            pages = self._context.pages
            matching_pages = [
                page
                for page in pages
                if not page.is_closed() and _origin(page.url) == self.start_origin
            ]
            if not matching_pages:
                raise RuntimeError(
                    "Open the target site in the attached Chrome profile before starting capture"
                )
            if len(matching_pages) > 1:
                raise RuntimeError(
                    "More than one target-origin tab is open. Leave only the page to capture open."
                )
            self._context.on("page", self._track_page)
            self._context.on("request", self._capture_request)
            self._context.on("response", self._capture_response)
            self._context.on("requestfailed", self._forget_request)
            self._track_page(matching_pages[0])
        except Exception:
            self._disconnect()
            raise

    def _disconnect(self) -> None:
        # browser.close() on a CDP connection disconnects Playwright. Do not close
        # the default context or any pages owned by the user's Chrome process.
        if self._browser is not None:
            with suppress(Exception):
                self._browser.close()
            self._browser = None
        if self._playwright is not None:
            with suppress(Exception):
                self._playwright.stop()
            self._playwright = None
        if self._cdp_proxy is not None:
            self._cdp_proxy.close()
            self._cdp_proxy = None
        self._context = None

    def _pages(self) -> list:
        try:
            return (
                [page for page in self._context.pages if page in self._tracked_pages]
                if self._context is not None
                else []
            )
        except Exception:
            return []

    def _track_page(self, page) -> None:
        if page in self._tracked_pages:
            return
        if self._tracked_pages:
            try:
                opener = page.opener()
            except Exception:
                return
            if opener is None or opener not in self._tracked_pages:
                return
        self._tracked_pages.add(page)
        page.on("popup", self._track_page)

    def _poll_page(self, page, now: float) -> None:
        if page.is_closed():
            return
        self._track_page(page)
        url = _canonicalize_page_url(page.url)
        if _origin(url) != self.start_origin or _is_capture_url_excluded(
            url, self.exclude_patterns
        ):
            self._page_urls.pop(page, None)
            self._next_snapshot_at.pop(page, None)
            return

        if self._page_urls.get(page) != url:
            self._inspected_links.pop(page, None)
            self._page_urls[page] = url
            self._next_snapshot_at[page] = now + _SNAPSHOT_SETTLE_SECONDS
        if now >= self._next_snapshot_at.get(page, 0):
            self._save_page(page)
            self._next_snapshot_at[page] = now + self.snapshot_interval

    def _save_current_pages(self, *, checkpoint: bool = False) -> None:
        for page in self._pages():
            if page.is_closed():
                continue
            self._save_page(page, checkpoint=checkpoint)

    def _save_page(self, page, *, checkpoint: bool = False) -> None:
        try:
            snapshot = page.evaluate(
                """([targetOrigin, excludeRegexes, caseInsensitive, maxHtmlChars]) => {
                    const url = new URL(window.location.href);
                    const values = [url.href, url.pathname || "/"];
                    const route = url.hash.startsWith("#!/")
                        ? url.hash.slice(2)
                        : url.hash.startsWith("#/") ? url.hash.slice(1) : null;
                    if (route) values.push(route.split("?", 1)[0]);
                    const excluded = values.some(value => excludeRegexes.some(source =>
                        new RegExp(source, caseInsensitive ? "si" : "s").test(value)
                    ));
                    if (url.origin !== targetOrigin || excluded) {
                        return {url: url.href, html: null, doctype: null};
                    }
                    const html = document.documentElement ? document.documentElement.outerHTML : "";
                    if (html.length > maxHtmlChars) {
                        return {url: url.href, html: null, doctype: null};
                    }
                    const doctype = document.doctype ? {
                        name: document.doctype.name,
                        publicId: document.doctype.publicId,
                        systemId: document.doctype.systemId
                    } : null;
                    return {url: url.href, html, doctype};
                }""",
                [
                    f"{self.start_origin[0]}://{self.start_origin[1]}",
                    self._exclude_regexes,
                    self._exclude_case_insensitive,
                    _MAX_HTML_CHARS,
                ],
            )
        except Exception:
            return

        if not isinstance(snapshot, dict):
            return
        raw_url = snapshot.get("url", "")
        if not isinstance(raw_url, str):
            return
        url = _canonicalize_page_url(raw_url)
        if _origin(url) != self.start_origin or _is_capture_url_excluded(
            url, self.exclude_patterns
        ):
            return
        html = snapshot.get("html")
        if not isinstance(html, str) or not html:
            return
        doctype = snapshot.get("doctype")
        if isinstance(doctype, dict):
            name = doctype.get("name", "")
            public_id = doctype.get("publicId", "")
            system_id = doctype.get("systemId", "")
            if isinstance(name, str) and name.isascii() and name.isalnum():
                if public_id:
                    html = (
                        f"<!DOCTYPE {name} PUBLIC {quoteattr(str(public_id))} "
                        f"{quoteattr(str(system_id))}>\n{html}"
                    )
                elif system_id:
                    html = (
                        f"<!DOCTYPE {name} SYSTEM {quoteattr(str(system_id))}>\n{html}"
                    )
                else:
                    html = f"<!DOCTYPE {name}>\n{html}"

        digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
        if not checkpoint and self._snapshot_hashes.get(url) == digest:
            return

        soup = BeautifulSoup(html, "html.parser")
        hash_route_targets = _hash_router_link_targets(soup, url, self.exclude_patterns)
        rewrite_links(
            soup,
            url,
            self.destination,
            to_local_path(urlparse(url), self.destination).parent,
            self.download_external_assets,
            self.external_domains,
        )
        _rewrite_hash_router_links(soup, url, self.destination, hash_route_targets)
        output_path = _page_output_path(url, self.destination)
        if checkpoint:
            output_path = self._checkpoint_path(output_path)
        try:
            saved = self._write_capture_bytes(output_path, str(soup).encode("utf-8"))
        except OSError:
            log.warning("Could not save an HTML snapshot to the selected destination.")
            return
        if not saved:
            self.stats.pages_skipped += 1
            return
        if checkpoint:
            self.stats.pages_checkpointed += 1
        else:
            self._snapshot_hashes[url] = digest
            self.stats.pages_saved = len(self._snapshot_hashes)

    @staticmethod
    def _checkpoint_path(page_path: Path) -> Path:
        index = 1
        while True:
            candidate = page_path.with_name(
                f"{page_path.stem}-state-{index:03d}{page_path.suffix}"
            )
            if not candidate.exists():
                return candidate
            index += 1

    def _remaining_capture_bytes(self, path: Path) -> int:
        existing_size = self._file_sizes.get(path, 0)
        return self.max_capture_bytes - self.stats.bytes_saved + existing_size

    def _write_capture_bytes(self, path: Path, content: bytes) -> bool:
        existing_size = self._file_sizes.get(path, 0)
        if len(content) > self._remaining_capture_bytes(path):
            return False
        create_dir(path.parent)
        path.write_bytes(content)
        self._file_sizes[path] = len(content)
        self.stats.bytes_saved += len(content) - existing_size
        return True

    def _request_frame_scope(self, frame) -> tuple[str, ...] | None:
        urls = []
        try:
            current_frame = frame
            while current_frame is not None:
                frame_url = _canonicalize_page_url(current_frame.url)
                if _origin(frame_url) != self.start_origin or _is_capture_url_excluded(
                    frame_url, self.exclude_patterns
                ):
                    return None
                urls.append(frame_url)
                current_frame = current_frame.parent_frame
        except Exception:
            # A detached frame or worker has no reliable authorized ancestry.
            return None
        return tuple(urls) if urls else None

    @staticmethod
    def _request_page(request):
        try:
            return request.frame.page
        except Exception:
            # Service workers and detached requests have no attributable page.
            return None

    def _capture_request(self, request, page=None) -> None:
        try:
            if page is None:
                page = self._request_page(request)
            if page not in self._tracked_pages or page.is_closed():
                return
            request_url = canonicalize_url(request.url)
            if urlparse(request_url).scheme not in (
                "http",
                "https",
            ) or _is_capture_url_excluded(request_url, self.exclude_patterns):
                return
            frame_scope = self._request_frame_scope(request.frame)
            if frame_scope is None:
                return
            self._authorized_requests[id(request)] = (page, frame_scope)
        except Exception:
            return

    def _forget_request(self, request) -> None:
        self._authorized_requests.pop(id(request), None)

    def _capture_response(self, response, page=None) -> None:
        try:
            request = response.request
            if page is None:
                page = self._request_page(request)
            if page not in self._tracked_pages:
                return
            authorization = self._authorized_requests.pop(id(request), None)
            if authorization is None or authorization[0] is not page:
                return
            if page.is_closed() or any(
                _origin(route_url) != self.start_origin
                or _is_capture_url_excluded(route_url, self.exclude_patterns)
                for route_url in authorization[1]
            ):
                return
            if _origin(page.url) != self.start_origin or _is_capture_url_excluded(
                _canonicalize_page_url(page.url), self.exclude_patterns
            ):
                return
            try:
                current_frame_scope = self._request_frame_scope(request.frame)
            except Exception:
                return
            if current_frame_scope is None:
                return

            url = canonicalize_url(response.url)
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or _is_capture_url_excluded(
                url, self.exclude_patterns
            ):
                return
            origin_matches = _origin(url) == self.start_origin
            external = not origin_matches
            if not origin_matches:
                if not self.download_external_assets:
                    return
                if not is_allowed_external(url, self.external_domains):
                    return
            if response.status == 206:
                self.stats.assets_skipped += 1
                return
            if response.status != 200:
                return
            if url in self._saved_assets:
                return

            resource_type = request.resource_type
            content_type = (
                response.headers.get("content-type", "").split(";", 1)[0].lower()
            )
            content_encoding = (
                response.headers.get("content-encoding", "").strip().casefold()
            )
            if content_encoding not in ("", "identity"):
                self.stats.assets_skipped += 1
                return
            suffix = Path(parsed.path).suffix.lower()
            is_wasm = suffix == ".wasm" or content_type == "application/wasm"
            if resource_type in _DATA_RESOURCE_TYPES:
                if not self.include_data_responses and not (
                    is_wasm and content_type == "application/wasm"
                ):
                    return
            elif is_wasm:
                if content_type != "application/wasm":
                    return
            elif resource_type not in _STATIC_RESOURCE_TYPES:
                # Permit WebAssembly requested through fetch, but keep API data
                # out of the mirror unless the user explicitly opts in.
                return
            elif not _static_content_type_matches(resource_type, content_type):
                return

            if not self.include_data_responses and (
                content_type in {"application/json", "text/json"}
                or suffix in _DATA_EXTENSIONS
            ):
                return
            destination = (
                cdn_local_path(parsed, self.destination)
                if external
                else to_local_asset_path(parsed, self.destination)
            )
            remaining_capture_bytes = self._remaining_capture_bytes(destination)
            if remaining_capture_bytes <= 0:
                self.stats.assets_skipped += 1
                return
            content_length = response.headers.get("content-length")
            if self.max_asset_bytes is not None:
                if not content_length:
                    self.stats.assets_skipped += 1
                    return
                try:
                    declared_size = int(content_length)
                    if (
                        declared_size < 0
                        or declared_size > self.max_asset_bytes
                        or declared_size > remaining_capture_bytes
                    ):
                        self.stats.assets_skipped += 1
                        return
                except ValueError:
                    self.stats.assets_skipped += 1
                    return

            body = response.body()
            if not body:
                return
            if len(body) > remaining_capture_bytes or (
                self.max_asset_bytes is not None and len(body) > self.max_asset_bytes
            ):
                self.stats.assets_skipped += 1
                return

            if not self._write_capture_bytes(destination, body):
                self.stats.assets_skipped += 1
                return
            self._saved_assets.add(url)
            self.stats.assets_saved += 1
        except Exception:
            # Response metadata can contain signed query strings. Avoid logging
            # response URLs or exception text from authenticated pages.
            log.debug("Skipped a browser response that could not be saved")
