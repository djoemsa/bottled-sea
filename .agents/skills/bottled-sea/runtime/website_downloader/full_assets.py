"""Collect only displayed static content from the controlled Chromium tab."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import re
import time
from pathlib import Path
from urllib.parse import quote, urldefrag, urljoin, urlsplit

import requests

from .session_capture import _static_content_type_matches
from .urltools import is_allowed_external

_CSS = re.compile(r"""(url\(\s*|@import\s+)(?:"([^"]*)"|'([^']*)'|([^\s)'"]+))""", re.I)
_SUFFIXES = {
    "application/font-woff": ".woff",
    "application/font-woff2": ".woff2",
    "application/x-font-opentype": ".otf",
    "application/x-font-ttf": ".ttf",
    "image/svg+xml": ".svg",
    "text/css": ".css",
}


def _origin(url):
    parts = urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


class Assets:
    def __init__(
        self, site: Path, url: str, domains: set[str], max_asset_bytes: int, max_capture_bytes: int
    ):
        self.site = site
        self.origin = _origin(url)
        self.domains = domains
        self.limit = min(max_asset_bytes or 25 * 1024**2, max_capture_bytes)
        self.remaining = max_capture_bytes
        self.names = {}
        self.retry = {}
        self.aliases = {}
        self.failed = set()
        self.styles = {}
        self.gaps: list[str] = []
        self.folder = site / "assets"
        if self.folder.is_symlink() or self.folder.resolve().parent != site.resolve():
            raise ValueError("Unsafe asset directory")
        self.folder.mkdir(exist_ok=True)

    def _allowed(self, url):
        parts = urlsplit(url)
        return (
            parts.scheme in ("https", "http")
            and parts.username is None
            and (
                _origin(url) == self.origin
                or (self.domains and is_allowed_external(url, self.domains))
            )
        )

    def attach(self, page):
        # Browser accounts for decompression. Limit its inspector buffer too,
        # before reading any response into Python (including chunked bodies).
        client = page.context.new_cdp_session(page)
        self.client = client
        frame = client.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        pending = {}
        observed = {}

        def requested(event):
            req = event["request"]
            url = req["url"]
            kind = event.get("type", "").lower()
            if (
                event.get("frameId") != frame
                or req["method"] != "GET"
                or kind not in ("image", "stylesheet", "font", "media")
                or not self._allowed(url)
            ):
                return
            redirect = event.get("redirectResponse")
            if redirect and self._allowed(redirect["url"]):
                self.aliases[redirect["url"]] = url
                self.retry.pop(redirect["url"], None)
            if re.search(
                r"\.(css|png|jpe?g|gif|ico|svg|webp|avif|woff2?|ttf|otf|mp[34]|webm)$",
                urlsplit(url).path,
                re.I,
            ):
                observed[event["requestId"]] = (url, kind)

        def response(event):
            data = event["response"]
            url = data["url"]
            kind = event["type"].lower()
            mime = data["mimeType"].lower()
            if observed.pop(event["requestId"], None) == (url, kind) and (
                data["status"] in (500, 502, 503, 504)
                or (data["status"] == 200 and _static_content_type_matches(kind, mime))
            ):
                self.retry[url] = kind
            else:
                self.retry.pop(url, None)
            if (
                event.get("frameId") == frame
                and data["status"] == 200
                and kind in ("stylesheet", "image", "font", "media")
                and _static_content_type_matches(kind, mime)
                and self._allowed(url)
                and url not in self.names
            ):
                pending[event["requestId"]] = [url, mime, 0]

        def chunk(event):
            item = pending.get(event["requestId"])
            if item:
                item[2] += event["dataLength"]

        def finish(event):
            key = event["requestId"]
            item = pending.pop(key, None)
            if not item:
                return
            url, mime, size = item
            if url in self.names:
                return
            if size > min(self.limit, self.remaining):
                self.gaps.append("Static asset exceeded capture limit")
                return
            try:
                data = client.send("Network.getResponseBody", {"requestId": key})
                body = (
                    base64.b64decode(data["body"])
                    if data["base64Encoded"]
                    else data["body"].encode()
                )
                self._store(url, mime, body)
            except Exception:
                self.failed.add(url)

        client.on("Network.requestWillBeSent", requested)
        client.on("Network.responseReceived", response)
        client.on("Network.dataReceived", chunk)
        client.on("Network.loadingFinished", finish)
        client.on("Network.loadingFailed", lambda e: pending.pop(e["requestId"], None))
        client.send(
            "Network.enable",
            {
                "maxResourceBufferSize": min(self.limit, 2**31 - 1),
                "maxTotalBufferSize": min(self.remaining, 128 * 1024**2),
            },
        )

    def _store(self, url, mime, body):
        if (
            not body
            or len(body) > min(self.limit, self.remaining)
            or body.lstrip()[:16].lower().startswith((b"<html", b"<!doctype html"))
        ):
            raise ValueError
        ext = _SUFFIXES.get(mime) or mimetypes.guess_extension(mime)
        if not ext or not re.fullmatch(r"\.[a-zA-Z0-9]+", ext):
            raise ValueError
        name = hashlib.sha256(url.encode()).hexdigest() + ext
        if mime == "text/css":
            self.styles[url] = body
        else:
            self._write(name, body)
        self.names[url] = name
        self.remaining -= len(body)

    def _recover(self):
        # Only retry browser-observed static GETs. Never forward credentials,
        # use ambient proxies/netrc, follow redirects or accept compressed retries.
        deadline = time.monotonic() + 15
        attempts = 0
        for url, kind in self.retry.items():
            if url in self.names:
                continue
            limit = min(self.limit, self.remaining)
            if limit <= 0 or attempts >= 16 or time.monotonic() >= deadline:
                break
            attempts += 1
            try:
                with requests.Session() as session:
                    session.trust_env = False
                    with session.get(
                        url,
                        stream=True,
                        allow_redirects=False,
                        headers={"Accept-Encoding": "identity"},
                        timeout=2,
                    ) as r:
                        mime = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
                        if (
                            r.status_code != 200
                            or r.url != url
                            or r.headers.get("Content-Encoding", "identity") != "identity"
                            or not _static_content_type_matches(kind, mime)
                        ):
                            continue
                        body = bytearray()
                        for chunk in r.iter_content(65536):
                            if len(body) + len(chunk) > limit or time.monotonic() >= deadline:
                                break
                            body.extend(chunk)
                        else:
                            self._store(url, mime, bytes(body))
            except (requests.RequestException, ValueError, OSError):
                continue
        self.retry.clear()
        if self.failed.difference(self.names):
            self.gaps.append("Static response unavailable or invalid")
        self.failed.clear()

    def _write(self, name, body):
        path = self.folder / name
        try:
            with path.open("xb") as output:
                output.write(body)
        except FileExistsError:
            if path.is_symlink() or path.stat().st_size != len(body) or path.read_bytes() != body:
                raise

    def _map(self, value, base, prefix="assets/"):
        value = value.strip()
        if not value or value.startswith(("#", "data:")):
            return value
        try:
            url, fragment = urldefrag(urljoin(base, value))
            for _ in range(20):
                if url in self.names or url not in self.aliases:
                    break
                url = self.aliases[url]
            name = self.names.get(url)
            if name:
                return prefix + name + ("#" + quote(fragment) if fragment else "")
        except ValueError:
            pass
        self.gaps.append("Unresolved asset " + hashlib.sha256(value.encode()).hexdigest()[:12])
        return "data:,"

    def _css(self, text, base, prefix="assets/"):
        def replace(match):
            value = next(v for v in match.groups()[1:] if v is not None)
            if value.startswith(("#", "data:")):
                return match[0]
            return match[1] + '"' + self._map(value, base, prefix) + '"'

        return _CSS.sub(replace, text)

    def rewrite(self, soup, url):
        self._recover()
        for source, raw in self.styles.items():
            body = self._css(raw.decode("utf-8-sig", "replace"), source, "").encode()
            if len(body) > min(self.limit, self.remaining + len(raw)):
                self.gaps.append("Rewritten CSS exceeded capture limit")
                continue
            self._write(self.names[source], body)
            self.remaining += len(raw) - len(body)
        self.styles.clear()
        for tag in soup.find_all("base"):
            url = urljoin(url, tag.get("href", ""))
            tag.decompose()
        for tag in soup.find_all("link"):
            if "stylesheet" not in tag.get("rel", []):
                tag.decompose()
                continue
            tag.attrs.pop("integrity", None)
            tag.attrs.pop("crossorigin", None)
            tag["href"] = self._map(tag.get("href", ""), url)
        for tag in soup.find_all("style"):
            if tag.string:
                tag.string.replace_with(self._css(str(tag.string), url))
        for tag in soup.find_all(style=True):
            tag["style"] = self._css(tag["style"], url)
        for tag in soup.find_all(["img", "source", "video", "audio", "image", "use", "input"]):
            for attr in ("src", "poster", "href", "xlink:href"):
                if tag.has_attr(attr):
                    tag[attr] = self._map(tag[attr], url)
            if tag.has_attr("srcset"):
                candidates = []
                for item in re.finditer(r"(\S+)(?:\s+([^,]*))?(?:,|$)", tag["srcset"]):
                    source, descriptor = item.groups()
                    candidates.append(
                        self._map(source, url) + (" " + descriptor if descriptor else "")
                    )
                tag["srcset"] = ", ".join(candidates)
