from __future__ import annotations

import argparse
import base64
import hashlib
import re
import secrets
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

_REPLAY = r"""(() => {
  const go = id => {
    if (/^(index|s[0-9]+)$/.test(id)) location.assign('/' + id + '.html');
  };
  document.addEventListener('click', event => {
    const control = event.target.closest('[data-sm-target]');
    if (control) {
      event.preventDefault();
      go(control.getAttribute('data-sm-target'));
    }
  }, true);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      const back = document.querySelector('[data-sm-parent]');
      if (back) go(back.getAttribute('data-sm-parent'));
    }
  });
  for (const dialog of document.querySelectorAll('dialog[open][data-sm-modal]')) {
    dialog.close();
    dialog.showModal();
  }
  for (const popover of document.querySelectorAll('[data-sm-popover]'))
    if (popover.showPopover) popover.showPopover();
})();"""
_HASH = base64.b64encode(hashlib.sha256(_REPLAY.encode()).digest()).decode()


class SafePreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory: str, **kwargs) -> None:
        self.root = Path(directory).resolve()
        self._authorized = False
        super().__init__(*args, directory=str(self.root), **kwargs)

    def parse_request(self) -> bool:
        self._replay = False
        if not super().parse_request():
            return False
        expected_host = self.server.preview_host
        if (self.headers.get("Host") or "").casefold() != expected_host.casefold():
            self.send_error(HTTPStatus.MISDIRECTED_REQUEST, "Unexpected Host header")
            return False
        fetch_site = self.headers.get("Sec-Fetch-Site", "").casefold()
        if fetch_site not in {"none", "same-origin"}:
            self.send_error(HTTPStatus.FORBIDDEN, "Cross-origin preview request denied")
            return False
        self._authorized = True
        return True

    def send_head(self):
        if not self._authorized:
            self.send_error(HTTPStatus.FORBIDDEN, "Preview access host required")
            return None

        path = Path(super().translate_path(self.path)).resolve()
        if not self._is_confined(path):
            self.send_error(HTTPStatus.NOT_FOUND, "Path is outside the preview directory")
            return None

        if path.is_dir():
            for index_name in self.index_pages:
                index = (path / index_name).resolve()
                if self._is_confined(index) and index.is_file():
                    path = index
                    break
            else:
                return self.list_directory(path)

        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None

        try:
            content = path.read_bytes()
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        if path.suffix.lower() in {".html", ".htm"}:
            content = self._sanitize_html(content)
            if content.startswith(b"<!--site-mirror-replay-v1-->"):
                self._replay = True
                content += ("<script>" + _REPLAY + "</script>").encode()

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Last-Modified", self.date_time_string(path.stat().st_mtime))
        self.end_headers()
        return BytesIO(content)

    def _is_confined(self, candidate: Path) -> bool:
        return candidate == self.root or self.root in candidate.parents

    @staticmethod
    def _sanitize_html(content: bytes) -> bytes:
        html = content.decode("utf-8", errors="replace")
        html = re.sub(
            r"<meta\b(?=[^>]*\bhttp-equiv\s*=\s*(?:\"refresh\"|'refresh'|refresh)(?:\s|/|>))[^>]*>",
            "",
            html,
            flags=re.IGNORECASE,
        )

        def strip_network_hints(match: re.Match[str]) -> str:
            tag = match.group(0)
            rel = re.search(
                r"\brel\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s/>]+))", tag, re.IGNORECASE
            )
            if not rel:
                return tag
            value = next((part for part in rel.groups() if part is not None), "")
            blocked = {"preconnect", "dns-prefetch", "prefetch", "prerender"}
            return "" if blocked.intersection(value.casefold().split()) else tag

        html = re.sub(r"<link\b[^>]*>", strip_network_hints, html, flags=re.IGNORECASE)
        return html.encode("utf-8")

    def end_headers(self) -> None:
        replay = getattr(self, "_replay", False)
        scripts = f"'sha256-{_HASH}'" if replay else "'none'"
        sandbox = "allow-same-origin allow-scripts" if replay else "allow-same-origin"
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'self'; script-src {scripts}; connect-src 'none'; "
            "object-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'; "
            f"sandbox {sandbox}; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "font-src 'self' data:; media-src 'self' data: blob:",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-DNS-Prefetch-Control", "off")
        super().end_headers()

    def log_message(self, _format: str, *_args: object) -> None:
        # Request paths may contain account identifiers or query values.
        pass

    def version_string(self) -> str:
        return "SiteMirrorPreview"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Serve a loopback-only local mirror with scripts, forms, and automatic navigation "
            "blocked, and file access confined to the mirror directory."
        )
    )
    parser.add_argument("--root", required=True, type=Path, help="Mirror directory to serve")
    parser.add_argument(
        "--start-page",
        help="Relative HTML file to open first, such as dashboard.html",
    )
    parser.add_argument("--port", default=8080, type=int, help="Loopback HTTP port")
    args = parser.parse_args()

    root = args.root.expanduser().resolve()
    if not root.is_dir():
        parser.error(f"Mirror directory does not exist: {root}")
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    try:
        start_path = _preview_start_path(root, args.start_page)
    except ValueError:
        parser.error("Start page must be a relative file inside the mirror directory")

    access_host = f"site-mirror-{secrets.token_hex(16)}.localhost"
    handler = partial(
        SafePreviewHandler,
        directory=str(root),
    )
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        server.preview_host = f"{access_host}:{server.server_port}"
        print(f"Serving a static preview at http://{server.preview_host}{start_path}.")
        print("Stop the server with Ctrl+C.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def _preview_start_path(root: Path, start_page: str | None) -> str:
    if start_page is None:
        return "/"
    relative = Path(start_page)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Start page must be a relative file inside the mirror")
    candidate = (root / relative).resolve()
    if candidate == root or root not in candidate.parents or not candidate.is_file():
        raise ValueError("Start page must be a relative file inside the mirror")
    return "/" + quote(relative.as_posix(), safe="/")


if __name__ == "__main__":
    raise SystemExit(main())
