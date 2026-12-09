from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from urllib.parse import urlparse

from .constants import DEFAULT_USER_AGENT
from .paths import cdn_local_path, create_dir, to_local_asset_path
from .urltools import canonical_netloc, is_allowed_external, is_httpish, is_internal

log = logging.getLogger(__name__)


class PlaywrightRenderer:
    """Small optional wrapper for JavaScript-rendered HTML pages with live asset capture and auto-scrolling."""

    def __init__(
        self,
        *,
        start_url: str,
        cookies: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout_ms: int = 30000,
        wait_until: str = "networkidle",
        user_agent: str | None = None,
        site_root: Path | None = None,
        download_external_assets: bool = False,
        external_domains: set[str] | None = None,
        on_asset_saved: Callable[[str, Path, int, str, dict[str, str]], None] | None = None,
        auto_scroll: bool = True,
    ) -> None:
        self.start_url = start_url
        self.cookies = cookies or {}
        self.headers = headers or {}
        self.timeout_ms = timeout_ms
        self.wait_until = wait_until
        self.user_agent = user_agent or DEFAULT_USER_AGENT
        self.site_root = site_root
        self.download_external_assets = download_external_assets
        self.external_domains = external_domains
        self.on_asset_saved = on_asset_saved
        self.auto_scroll = auto_scroll
        self.root_netloc = canonical_netloc(urlparse(start_url))
        self._playwright = None
        self._browser = None
        self._context = None

    def __enter__(self) -> PlaywrightRenderer:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "JavaScript rendering needs the optional Playwright extra. "
                "Install it with: pip install -e .[render] && playwright install chromium"
            ) from exc

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=True)
        self._context = self._browser.new_context(
            user_agent=self.user_agent,
            extra_http_headers=self.headers or None,
        )
        self._add_cookies()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._context is not None:
            self._context.close()
        if self._browser is not None:
            self._browser.close()
        if self._playwright is not None:
            self._playwright.stop()

    def _add_cookies(self) -> None:
        if not self.cookies or self._context is None:
            return
        parsed = urlparse(self.start_url)
        cookie_url = f"{parsed.scheme}://{parsed.netloc}"
        self._context.add_cookies(
            [
                {"name": name, "value": value, "url": cookie_url}
                for name, value in self.cookies.items()
            ]
        )

    def _scroll_page(self, page) -> None:
        try:
            scroll_script = """
            async () => {
                const getDocHeight = () => Math.max(
                    document.body ? document.body.scrollHeight : 0,
                    document.documentElement ? document.documentElement.scrollHeight : 0,
                    1000
                );
                let currentPos = 0;
                const step = 450;
                const maxLoops = 150;
                let loops = 0;
                
                while (loops < maxLoops) {
                    const docHeight = getDocHeight();
                    currentPos = Math.min(currentPos + step, docHeight);
                    window.scrollTo(0, currentPos);
                    if (window.lenis && typeof window.lenis.scrollTo === 'function') {
                        window.lenis.scrollTo(currentPos, { immediate: true });
                    }
                    await new Promise(r => setTimeout(r, 120));
                    if (currentPos >= docHeight) {
                        break;
                    }
                    loops++;
                }
                // Settle at bottom to ensure trailing requests trigger
                await new Promise(r => setTimeout(r, 1000));
                // Scroll back to top
                window.scrollTo(0, 0);
                if (window.lenis && typeof window.lenis.scrollTo === 'function') {
                    window.lenis.scrollTo(0, { immediate: true });
                }
                await new Promise(r => setTimeout(r, 400));
            }
            """
            page.evaluate(scroll_script)
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except Exception:
                pass
        except Exception as exc:
            log.warning("Auto-scroll encountered error: %s", exc)

    def fetch(self, url: str) -> str:
        if self._context is None:
            raise RuntimeError("Renderer is not started")

        page = self._context.new_page()
        saved_urls: set[str] = set()

        def _on_response(response) -> None:
            if not self.site_root:
                return
            try:
                res_url = response.url
                if not is_httpish(res_url):
                    return
                # Do not overwrite the main page HTML from network response
                if res_url.rstrip("/") == url.rstrip("/"):
                    return
                if response.status not in (200, 206, 304):
                    return
                if res_url in saved_urls:
                    return

                parsed = urlparse(res_url)
                is_ext = not is_internal(res_url, self.root_netloc)
                if is_ext:
                    if not self.download_external_assets:
                        return
                    if self.external_domains and not is_allowed_external(res_url, self.external_domains):
                        return
                    dest_path = cdn_local_path(parsed, self.site_root)
                else:
                    dest_path = to_local_asset_path(parsed, self.site_root)

                # Skip if already exists on disk
                if dest_path.exists() and dest_path.stat().st_size > 0:
                    saved_urls.add(res_url)
                    if self.on_asset_saved:
                        self.on_asset_saved(res_url, dest_path, response.status, "", {})
                    return

                try:
                    body = response.body()
                except Exception:
                    return

                if body:
                    create_dir(dest_path.parent)
                    dest_path.write_bytes(body)
                    saved_urls.add(res_url)
                    log.info("Playwright intercepted asset: %s -> %s", res_url, dest_path.name)
                    if self.on_asset_saved:
                        self.on_asset_saved(
                            res_url,
                            dest_path,
                            response.status,
                            response.headers.get("content-type", ""),
                            dict(response.headers),
                        )
            except Exception as exc:
                log.debug("Response interception error: %s", exc)

        page.on("response", _on_response)

        try:
            try:
                page.goto(url, wait_until=self.wait_until, timeout=self.timeout_ms)
            except Exception as exc:
                if self.wait_until == "networkidle":
                    log.warning(
                        "Page.goto '%s' timed out waiting for networkidle (%sms). "
                        "Falling back to current rendered DOM state: %s",
                        url,
                        self.timeout_ms,
                        exc,
                    )
                else:
                    raise

            if self.auto_scroll:
                self._scroll_page(page)

            return page.content()
        finally:
            page.close()

