"""Exercise an archive through the trusted Site Mirror preview handler."""

from __future__ import annotations

import base64
import runpy
import secrets
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import quote, unquote, urldefrag


def verify(site: Path, preview_script: Path, baselines: dict | None = None) -> list[str]:
    """Use only the bundled preview_script, never one from the site directory."""
    site = site.resolve(strict=True)
    pages = sorted(
        quote(p.relative_to(site).as_posix())
        for p in site.rglob("*")
        if p.is_file() and p.suffix.lower() in {".html", ".htm"}
    )
    if not pages:
        return ["No captured HTML to verify"]
    handler = runpy.run_path(str(preview_script))["SafePreviewHandler"]
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(site))) as server:
        server.preview_host = f"site-mirror-{secrets.token_hex(16)}.localhost:{server.server_port}"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # The capture thread may already own a synchronous Playwright loop.
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(
                    _inspect, f"http://{server.preview_host}/", pages, baselines or {}
                ).result()
        finally:
            server.shutdown()
            thread.join()


def _inspect(base: str, pages: list[str], baselines: dict) -> list[str]:
    from playwright.sync_api import Error, sync_playwright

    gaps: set[str] = set()
    hidden = set()
    seen = set()

    def issue(reason: str) -> None:
        # Never persist URLs, console contents or page text in diagnostics.
        gaps.add(f"Offline page {number} at {width}px: {reason}")

    def restrict(route) -> None:
        if route.request.url.startswith(base) and route.request.method in {"GET", "HEAD"}:
            route.continue_()
        else:
            issue("external or unsafe request")
            route.abort()

    def failed(request) -> None:
        if request.failure != "net::ERR_ABORTED":
            issue(f"failed {request.resource_type}")

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error:
            browser = playwright.chromium.launch(channel="chrome")
        pixels = browser.new_page()
        defaults = [(1440, 900), (768, 900), (390, 900)]
        dimensions = {(b["width"], b["height"]) for b in baselines.values()}
        for width, height in defaults + sorted(dimensions.difference(defaults)):
            context = browser.new_context(
                service_workers="block", viewport={"width": width, "height": height}
            )
            context.route("**/*", restrict)
            context.route_web_socket("**/*", lambda ws: ws.close())
            context.set_default_timeout(5000)
            page = context.new_page()
            page.on("pageerror", lambda _: issue("script error"))
            # Chromium reports the preview sandbox blocking the automation
            # event helpers even for plain links in script-free pages.
            page.on(
                "console",
                lambda msg: (
                    issue("console error")
                    if msg.type == "error"
                    and not msg.text.startswith("Blocked script execution in ")
                    and msg.location.get("url") != base + "favicon.ico"
                    else None
                ),
            )
            context.on("requestfailed", failed)
            context.on(
                "response",
                lambda r: (
                    issue(f"{r.request.resource_type} HTTP {r.status}") if r.status >= 400 else None
                ),
            )
            for number, path in enumerate(pages, 1):
                url = base + path
                expected = baselines.get(unquote(path))
                match = expected and (expected["width"], expected["height"]) == (width, height)
                if not match and (width, height) not in defaults:
                    continue
                try:
                    response = page.goto(url)
                    if not response or response.status != 200 or page.url != url:
                        issue("unexpected navigation")
                        continue
                    for error in page.evaluate(_CHECK_RENDER):
                        issue(error)
                    if match:
                        page.evaluate("xy => scrollTo(...xy)", expected["scroll"])
                        actual = baseline(page)
                        if actual["style"] != expected["style"]:
                            issue("body style mismatch")
                        delta = pixels.evaluate(_PIXEL_DIFF, [expected["png"], actual["png"]])
                        if delta > 0.02:
                            issue(f"viewport pixels differ by {delta:.1%}")
                    if (width, height) not in defaults:
                        continue
                    controls = page.locator("[data-sm-target], [data-sm-parent]")
                    for index in range(controls.count()):
                        link = controls.nth(index)
                        key = (number, index + 1)
                        if not link.is_visible():
                            if link.get_attribute("data-sm-parent") is None:
                                hidden.add(key)
                            continue
                        seen.add(key)
                        destination = link.evaluate(
                            "a => new URL((a.dataset.smTarget || a.dataset.smParent) + '.html',location.href).href"
                        )
                        if not destination.startswith(base) or urldefrag(destination).url == url:
                            issue(f"invalid transition {index + 1}")
                            continue
                        try:
                            link.click(timeout=1500)
                            page.wait_for_url(
                                lambda u, expected=destination: u == expected, timeout=2000
                            )
                        except Error:
                            issue(f"broken transition {index + 1}")
                        finally:
                            page.goto(url)
                except Error:
                    issue("browser check incomplete")
            context.close()
        browser.close()
    for number, control in hidden - seen:
        gaps.add(f"Offline page {number}: transition {control} hidden at all tested widths")
    return sorted(gaps)


_CHECK_RENDER = """async () => {
    const errors = [];
    for (const img of document.images) img.loading = 'eager';
    const rendered = await Promise.race([
        Promise.all([document.fonts.ready, ...Array.from(document.images, img =>
            img.decode().catch(() => errors.push('undecodable image')))]),
        new Promise(resolve => setTimeout(() => resolve(null), 4000))
    ]);
    if ([...document.querySelectorAll('button,[role=button],[role=tab],[role=menuitem]')]
        .some(e => e.getClientRects().length && getComputedStyle(e).visibility === "visible" &&
        !e.closest('[data-sm-target],[data-sm-scanned],:disabled,[aria-disabled=true],[aria-selected=true]') &&
        (!document.querySelector(':modal') || e.closest(':modal'))))
        errors.push('unexplored visible control, repeat discovery at this width');
    if (!rendered) errors.push('asset timeout');
    if (!document.body?.childElementCount && !document.body?.innerText.trim())
        errors.push('empty document');
    if ([...document.querySelectorAll('link[rel~="stylesheet"]')]
            .some(link => !link.disabled && matchMedia(link.media || 'all').matches && !link.sheet))
        errors.push('missing stylesheet');
    if ([...document.fonts].some(font => font.status === 'error'))
        errors.push('missing font');
    if (document.documentElement.scrollWidth > innerWidth + 2)
        errors.push('horizontal overflow');
    return errors;
}"""


def baseline(page) -> dict:
    """Sensitive in-memory reference. Never write to an archive or logs."""
    result = page.evaluate("""() => {
        const style = getComputedStyle(document.body || document.documentElement);
        return {width: innerWidth, height: innerHeight, scroll: [scrollX, scrollY],
                style: [style.color, style.backgroundColor, style.fontFamily,
                        style.fontSize, style.display]};
    }""")
    if not all(type(result[k]) is int and 0 < result[k] <= 8192 for k in ("width", "height")):
        raise ValueError("Invalid screenshot dimensions")
    image = page.screenshot(scale="css", caret="hide", timeout=5000)
    result["png"] = base64.b64encode(image).decode("ascii")
    return result


# Decode on an isolated blank page. No captured code receives either image.
_PIXEL_DIFF = """async images => {
    const frames = await Promise.all(images.map(async data => {
        const img = new Image();
        img.src = 'data:image/png;base64,' + data;
        await img.decode();
        const canvas = document.createElement('canvas');
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0);
        return ctx.getImageData(0, 0, img.width, img.height);
    }));
    const [a, b] = frames;
    if (a.width !== b.width || a.height !== b.height) return 1;
    let changed = 0;
    for (let i = 0; i < a.data.length; i += 4) {
        if (Math.abs(a.data[i] - b.data[i]) > 24 ||
            Math.abs(a.data[i+1] - b.data[i+1]) > 24 ||
            Math.abs(a.data[i+2] - b.data[i+2]) > 24) changed++;
    }
    return changed / (a.width * a.height);
}"""
