"""Build a private, relocatable archive from observed browser states."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from contextlib import contextmanager
from pathlib import Path

from bs4 import BeautifulSoup

from .explore import _restore, explore
from .full_assets import Assets
from .offline_check import baseline, verify
from .session_capture import (
    CDPSessionRecorder,
    _is_capture_url_excluded,
    _is_link_or_junction,
    _prepare_capture_destination,
)
from .urltools import normalize_external_domains


@contextmanager
def browser_page(args, url, root):
    from playwright.sync_api import Error, sync_playwright

    if args.capture_session:
        recorder = CDPSessionRecorder(
            start_url=url, destination=root, cdp_endpoint=args.cdp_endpoint
        )
        recorder._connect()
        try:
            # Only the bounded static collector should write responses in full mode.
            context = recorder._context
            context.remove_listener("request", recorder._capture_request)
            context.remove_listener("response", recorder._capture_response)
            page = context.new_page()
            try:
                yield page
            finally:
                page.close()
        finally:
            recorder._disconnect()
    else:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Error:
                browser = pw.chromium.launch(channel="chrome")
            try:
                yield browser.new_page(
                    service_workers="block", viewport={"width": 1440, "height": 900}
                )
            finally:
                browser.close()


def sanitize(html, url, assets):
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select(
        "script,iframe,frame,object,embed,base,meta[http-equiv],link:not([rel~=stylesheet]),noscript"
    ):
        node.decompose()
    for node in soup.find_all(True):
        for key in list(node.attrs):
            if (
                key.startswith(("on", "data-sm-"))
                and key not in ("data-sm-id", "data-sm-modal", "data-sm-popover")
                or key
                in {
                    "action",
                    "formaction",
                    "ping",
                    "target",
                    "nonce",
                    "integrity",
                    "srcdoc",
                    "autofocus",
                    "download",
                }
            ):
                del node[key]
        if node.has_attr("contenteditable"):
            node.attrs.pop("contenteditable", None)
        if node.name in ("input", "textarea"):
            node.attrs.pop("value", None)
            node.clear()
        if node.name not in ("link", "image", "use"):
            for key in ("href", "xlink:href"):
                if not str(node.get(key, "")).startswith("#"):
                    node.attrs.pop(key, None)
    assets.rewrite(soup, url)
    return str(soup)


class LocalReferences:
    """Only permit local hashed resources in previously captured HTML."""

    def rewrite(self, soup, url):
        for tag in soup.find_all(True):
            for attr in ("href", "src", "poster", "xlink:href"):
                val = tag.get(attr, "")
                if (
                    val
                    and not val.startswith(("#", "data:"))
                    and not re.fullmatch(r"assets/[a-f0-9]{64}[.][a-zA-Z0-9]+(#[^ ]*)?", val)
                ):
                    del tag[attr]


def render(html, parent, links):
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select("[data-sm-id]"):
        trigger = node.attrs.pop("data-sm-id", None)
        node["data-sm-scanned"] = ""
        if trigger in links:
            if node.name == "a":
                node["href"] = links[trigger] + ".html"
            if node.name not in ("input", "button", "a", "summary"):
                node["tabindex"] = "0"
            node["style"] = node.get("style", "") + ";cursor:pointer"
            node["data-sm-target"] = links[trigger]
    if parent and soup.body:
        back = soup.new_tag("a", href=parent + ".html")
        back["data-sm-parent"] = parent
        back.string = "Back to previous view"
        back["style"] = (
            "position:fixed;left:0;bottom:0;z-index:2147483647;background:white;color:black;font:12px sans-serif;padding:3px"
        )
        if soup.select_one("dialog[data-sm-modal]"):
            back["hidden"] = ""
        soup.body.append(back)
    return b"<!--site-mirror-replay-v1-->" + str(soup).encode()


def preview_helper():
    helper = Path(__file__).resolve().parents[2] / "scripts/serve_preview.py"
    if not helper.exists() and Path(__file__).resolve().parents[2].name == "legacy":
        helper = (
            Path(__file__).resolve().parents[3]
            / ".agents/skills/bottled-sea/scripts/serve_preview.py"
        )
    if not helper.is_file():
        raise ValueError("Run from the bundled skill project")
    return helper


def run(args, url, patterns):
    """Preserve the first archive and keep supplemental passes isolated."""
    first = Path(args.destination).expanduser().absolute()
    code = _capture(args, url, patterns)
    if code != 3 or args.resume:
        return code
    reports = first / "reports"
    manifest = json.loads((reports / "manifest.json").read_text())
    issues = json.loads((reports / "unresolved.json").read_text())
    widths = sorted(
        {
            int(m[1])
            for item in issues
            if (m := re.search(r"at (390|768|1440)px: unexplored visible control", item))
            and int(m[1]) != (args.viewport_width or 1440)
        }
    )
    # Retry only observed recoverable failures. Never revisit blocked actions.
    transient = (
        "unavailable or changed",
        "Static response unavailable",
        "asset timeout",
        "missing stylesheet",
        "undecodable image",
        "browser check incomplete",
    )
    retry = any(any(reason in item for reason in transient) for item in issues)
    best = manifest
    stalled = 0
    attempts = []
    remaining = args.max_capture_bytes - manifest["bytes"]
    while remaining > 0 and (widths or (retry and stalled < 2)):
        responsive = bool(widths)
        child = copy.copy(args)
        child.viewport_width = widths.pop(0) if responsive else args.viewport_width
        child.destination = first.with_name(first.name + ".pass" + str(len(attempts) + 2))
        child.max_capture_bytes = remaining
        child.retry_wait = 800 * (stalled + 1)
        try:
            result = _capture(child, url, patterns)
            stats = json.loads((child.destination / "reports/manifest.json").read_text())
        except Exception as exc:
            attempts.append(dict(status="FAILED", reason=type(exc).__name__))
            break
        attempts.append(
            dict(
                status=stats["status"],
                width=child.viewport_width or 1440,
                states=len(stats["states"]),
                gaps=stats["gaps"],
            )
        )
        remaining -= stats["bytes"]
        if not responsive:
            if result == 0 or result == 1:
                break
            if len(stats["states"]) >= len(best["states"]) and stats["gaps"] < best["gaps"]:
                best = stats
                stalled = 0
            else:
                stalled += 1
    if attempts:
        (reports / "passes.json").write_text(json.dumps(attempts, indent=2))
        with (first / "COVERAGE.md").open("a", encoding="utf8") as report:
            report.write(
                "\nAdditional attempts are recorded in reports/passes.json. Check sibling .pass2 and later outputs separately.\n"
            )
    return code


def _capture(args, url, patterns):
    root = _prepare_capture_destination(Path(args.destination))
    site = root / "site"
    site.mkdir()
    reports = root / "reports"
    reports.mkdir()
    helper = preview_helper()
    shutil.copyfile(helper, root / "serve_preview.py")
    assets = Assets(
        site,
        url,
        normalize_external_domains(args.external_domains) or set(),
        args.max_asset_bytes,
        args.max_capture_bytes,
    )
    states, links, baselines = {}, {}, {}
    gaps = []

    work = _prepare_capture_destination(root.with_name(root.name + ".progress"))
    checkpoint = work / "queue.json"
    signature = hashlib.sha256(
        repr(
            (
                url,
                patterns,
                args.capture_session,
                args.external_domains,
                args.viewport_width or 1440,
            )
        ).encode()
    ).hexdigest()
    (work / "scope").write_text(signature)

    def persist():
        temp = work / "links.tmp"
        temp.write_text(json.dumps(links))
        temp.replace(work / "links.json")

    if args.resume:
        if args.capture_session:
            raise ValueError("Private sessions require a fresh capture to prevent mixing accounts")
        old = args.resume.absolute()
        prior = old.with_name(old.name + ".progress")

        def trusted(path):
            if path.resolve() != path or _is_link_or_junction(path) or not path.is_file():
                raise ValueError("Invalid checkpoint file")
            return path

        if trusted(prior / "scope").read_text() != signature:
            raise ValueError("Scope changed")
        shutil.copyfile(trusted(prior / "queue.json"), checkpoint)
        seen, _, _ = _restore(checkpoint, url)
        ids = set(seen.values())
        if ids:
            links = json.loads(trusted(prior / "links.json").read_text())
            for source, items in list(links.items()):
                links[source] = {
                    k: v for k, v in items.items() if v in ids and re.fullmatch("c[0-9]+", k)
                }
            for state in ids:
                path = trusted(prior / (state + ".json"))
                html, parent = json.loads(path.read_text(encoding="utf8"))
                if parent and parent not in ids:
                    raise ValueError("Invalid parent")
                assets.remaining -= len(html.encode())
                if assets.remaining < 0:
                    raise ValueError("Resume limit exceeded")
                html = sanitize(html, "", LocalReferences())
                states[state] = html, parent
                shutil.copyfile(path, work / path.name)
            for item in (old / "site/assets").iterdir():
                if not re.fullmatch(r"[0-9a-f]{64}\.[a-zA-Z0-9]+", item.name):
                    raise ValueError("Invalid asset")
                size = trusted(item).stat().st_size
                if size > min(assets.remaining, assets.limit):
                    raise ValueError("Resume limit exceeded")
                assets.remaining -= size
                shutil.copyfile(item, assets.folder / item.name)
            gaps.append("Resumed views checked offline without original visual baseline")
        persist()

    def edge(source, trigger, target):
        if source != target:
            links.setdefault(source, {})[trigger] = target
            persist()

    def save(page, state, parent, trigger):
        page.evaluate("""() => {
            for(const d of document.querySelectorAll("dialog:modal")) d.setAttribute("data-sm-modal","");
            for(const p of document.querySelectorAll(":popover-open")) p.setAttribute("data-sm-popover","");
        }""")
        if page.evaluate(
            """() => [...document.querySelectorAll('*')].some(
            e => (e.shadowRoot || e.matches('iframe,canvas,frame')) && e.getClientRects().length)"""
        ):
            gaps.append(state + ": embedded or custom rendering requires inspection")
        baselines[state + ".html"] = baseline(page)
        html = sanitize(page.content(), page.evaluate("document.baseURI"), assets)
        size = len(html.encode())
        if size > assets.remaining:
            raise ValueError("Capture size exceeded")
        assets.remaining -= size
        states[state] = (html, parent)
        (work / (state + ".json")).write_text(json.dumps(states[state]), encoding="utf8")
        if parent:
            edge(parent, trigger, state)
        persist()

    save.edge = edge
    with browser_page(args, url, root) as page:
        page.set_viewport_size({"width": args.viewport_width or 1440, "height": 900})
        assets.attach(page)
        gaps.extend(
            explore(
                page,
                url,
                save,
                args.max_pages,
                checkpoint=checkpoint,
                settle_ms=getattr(args, "retry_wait", 0),
                allowed=lambda u: not _is_capture_url_excluded(u, patterns),
            )
        )
        for state, (html, parent) in states.items():
            data = render(html, parent, links.get(state, {}))
            assets.remaining += len(html.encode()) - len(data)
            if assets.remaining < 0:
                raise ValueError("Capture size exceeded")
            (site / (state + ".html")).write_bytes(data)
    checks = verify(site, helper, baselines)
    gaps = sorted(set(gaps + assets.gaps + checks))
    status = "BLOCKED" if not states else "PARTIAL" if gaps else "VERIFIED"
    summary = dict(
        status=status,
        bytes=args.max_capture_bytes - assets.remaining,
        states=list(states),
        assets=len(list(assets.folder.iterdir())),
        transitions=sum(map(len, links.values())),
        gaps=len(gaps),
    )
    for name, value in (
        ("manifest", summary),
        ("interactions", links),
        ("verification", checks),
        ("unresolved", gaps),
    ):
        (reports / (name + ".json")).write_text(json.dumps(value, indent=2), encoding="utf8")
    (root / "COVERAGE.md").write_text(
        "# " + status + "\n\n" + json.dumps(summary) + "\n\n" + "\n".join("- " + g for g in gaps),
        encoding="utf8",
    )
    (root / "README.md").write_text(
        "# Private offline archive\n\nRun from this directory with Python 3.10+\n\n"
        "    python serve_preview.py --root site --start-page index.html\n\n"
        "Open the printed URL. Keep this folder private. Never serve it with a generic server. "
        "Playwright captured rendered views and static assets. Local links replay saved states. "
        "Original scripts, backend actions and forms are disabled. See COVERAGE.md for gaps. "
        "Verification covers discovered states only.\n",
        encoding="utf8",
    )
    print(json.dumps(summary))
    return {"BLOCKED": 1, "PARTIAL": 3, "VERIFIED": 0}[status]
