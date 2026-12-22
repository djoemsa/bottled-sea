"""Bounded breadth-first exploration of browser-visible read-only states."""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit

from .urltools import canonical_netloc

# Labels alone cannot establish safety. Require a navigation or presentation
# affordance as well as checking both the destination and accessible name.
_RISK = re.compile(
    r"delete|remove|reset|purchase|checkout|logout|log[ -]?out|sign[ -]?(out|in|up)|"
    r"unsubscribe|revoke|destroy|update|disable|enable|confirm|submit|send|invite|"
    r"transfer|withdraw|pay(?:\b|now)|save|create|export|download|upload|connect|"
    r"reveal|secret|password|token|copy|regenerate|rotate|cancel|activate|"
    r"\b(?:add|buy|join|accept|agree|like|vote|share|publish|run|start|stop|"
    r"apply|subscribe|install|approve|reject|edit|switch|mark|clear|redeem)\b",
    re.I,
)
_VIEW = re.compile(
    r"^(?:open|view|expand|collapse|close|dismiss|details?|info|help|learn more|"
    r"next|previous|prev|back|more|menu|options|navigation|settings|faq|"
    r"show (?:more|less|details|menu|info|help|dialog|modal)|load more)\b",
    re.I,
)
# Applied only to the disposable exploration page, never the user's tabs.
_RESTRICT = r"""(() => {
  const block = (object, property, value) => {
    if (!object) return;
    const desc = Object.getOwnPropertyDescriptor(object, property);
    if (desc && !desc.configurable) return;
    Object.defineProperty(object, property, {value, writable:false, configurable:false});
  };
  const deny = function() {throw new DOMException('Unavailable during capture','NotAllowedError')};
  for (const name of ['Worker','SharedWorker','WebSocket','WebSocketStream','WebTransport',
                      'RTCPeerConnection','webkitRTCPeerConnection','EventSource']) {
    if (name in window) block(window, name, deny);
  }
  block(window,'open',()=>null);
  block(Navigator.prototype,'sendBeacon',()=>false);
  block(window.ServiceWorkerContainer?.prototype,'register',()=>Promise.reject(
     new DOMException('Unavailable during capture','NotAllowedError')));
  block(HTMLFormElement.prototype,'submit',()=>{});
  block(HTMLFormElement.prototype,'requestSubmit',()=>{});
  const cancel = e => {e.preventDefault();e.stopImmediatePropagation()};
  addEventListener('submit',cancel,true);
  for (const event of ['click','auxclick']) addEventListener(event,e => {
    const a = e.composedPath().find(n => n.matches?.('a,area'));
    if (!a) return;
    const target = a.getAttribute('target') || document.querySelector('base[target]')?.target;
    if (a.hasAttribute('download') || a.hasAttribute('ping') ||
        (target && target.toLowerCase() !== '_self')) cancel(e);
  },true);
})()"""

_SETTLE = r"""() => new Promise(resolve => {
  let quiet;
  const finish = () => {
    observer.disconnect();
    clearTimeout(quiet);
    clearTimeout(limit);
    resolve();
  };
  const reset = () => {
    clearTimeout(quiet);
    quiet = setTimeout(finish, 450);
  };
  const observer = new MutationObserver(reset);
  const limit = setTimeout(finish, 3000);
  observer.observe(document, {subtree:true, childList:true, characterData:true,
    attributes:true, attributeFilter:['hidden','open','aria-expanded','aria-busy','aria-selected']});
  reset();
})"""

_SCAN = r"""() => {
  const selector = 'a[href],button,summary,[role=button],[role=link],[role=tab],'+
    '[role=menuitem],[aria-expanded],[aria-haspopup],[aria-controls],[onclick],input[type=submit],[onmouseenter],[onmouseover],[data-bs-toggle=tooltip]';
  const controls = [];
  const shown = e => e.getClientRects().length && getComputedStyle(e).visibility==='visible';
  for (const el of document.querySelectorAll('[data-sm-id]')) el.removeAttribute('data-sm-id');
  const scope = Array.from(document.querySelectorAll(':modal,[aria-modal=true]')).filter(shown).pop() || document;
  for (const el of scope.querySelectorAll(selector)) {
    if (!shown(el) || el.matches(':disabled,[aria-disabled=true],[aria-selected=true]')) continue;
    const attr = name => el.getAttribute(name) || '';
    const label = attr('aria-labelledby').split(/\s+/).map(
        id=>document.getElementById(id)?.textContent||'').join(' ');
    const text = [attr('aria-label'),label,attr('title'),el.innerText,
      el.querySelector('img')?.alt, el.querySelector('svg title')?.textContent]
      .filter(Boolean).join(' ').trim().replace(/\s+/g,' ').slice(0,300);
    const panel = document.getElementById(attr('aria-controls') || attr('popovertarget'));
    const presentation = !!panel?.matches('dialog,[popover],[role=dialog],[role=menu],[role=tabpanel],nav');
    const id = 'c'+controls.length;
    el.setAttribute('data-sm-id',id);
    controls.push({id,text,presentation, href: el.matches('a[href]') ? el.href : '',
      blocked: el.hasAttribute('download') || !!attr('ping') ||
        (el.form && ['submit','reset'].includes(el.type)) ||
        attr('role')==='switch' || el.hasAttribute('aria-pressed'),
      hover: el.matches('[onmouseenter],[onmouseover],[data-bs-toggle=tooltip]') &&
        !el.matches('button,a,[onclick],[role=button]'),
      view: el.matches('summary,[role=tab],[aria-expanded],[aria-haspopup=true],'+
        '[aria-haspopup=menu],[aria-haspopup=dialog],[popovertarget],[data-bs-toggle=modal]'),
      flags: [attr('aria-expanded'),attr('aria-selected'),attr('data-state')]});
  }
  return {controls, text:document.body.innerText.slice(0,150000),
    overlays:Array.from(document.querySelectorAll('dialog,[role=dialog],[role=menu],'+
        '[role=tabpanel],details[open],[popover]')).filter(shown).map(
        e=>[e.tagName,e.id,e.getAttribute('aria-label')]),
    auth: Array.from(document.querySelectorAll('input[type=password],input[autocomplete=one-time-code]')).some(shown)};
}"""


def _digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _restore(checkpoint, url):
    if not checkpoint or not checkpoint.exists():
        return {}, [], deque([[]])
    data = json.loads(checkpoint.read_text(encoding="utf8"))
    seen, gaps, paths = data["seen"], data["gaps"], data["queue"]
    expected = {"index" if i == 0 else f"s{i}" for i in range(len(seen))}
    if (
        data["start"] != _digest(url)
        or set(seen.values()) != expected
        or any(not re.fullmatch("[a-f0-9]{64}", key) for key in seen)
        or any(
            not re.fullmatch(
                r"(?:index|s[0-9]+)/c[0-9]+: (?:restricted or ambiguous|no visible change)|interaction budget reached",
                gap,
            )
            for gap in gaps
        )
        or any(
            source not in expected or not re.fullmatch("c[0-9]+", trigger)
            for path in paths
            for source, trigger in path
        )
    ):
        raise ValueError("Invalid exploration checkpoint")
    return seen, gaps, deque(paths)


def _persist(checkpoint, url, seen, gaps, queue):
    if checkpoint is None:
        return
    with NamedTemporaryFile("w", encoding="utf8", dir=checkpoint.parent, delete=False) as temp:
        json.dump(dict(start=_digest(url), seen=seen, gaps=gaps, queue=list(queue)), temp)
    Path(temp.name).replace(checkpoint)


def explore(
    page, url, save, max_pages=50, *, allowed=None, checkpoint: Path | None = None, settle_ms=0
):
    """Save each distinct view once. Never include account labels or URLs in gaps."""
    origin = urlsplit(url)
    seen, gaps, queue = _restore(checkpoint, url)
    routes = {}
    inventory = {}
    failed = []
    edge = getattr(save, "edge", None)
    cdp = page.context.new_cdp_session(page)

    def in_scope(target):
        try:
            parsed = urlsplit(target)
            return (
                parsed.scheme == origin.scheme
                and parsed.scheme in {"http", "https"}
                and not parsed.username
                and not parsed.password
                and canonical_netloc(parsed) == canonical_netloc(origin)
                and not _RISK.search(
                    unquote(parsed.path + "?" + parsed.query + "#" + parsed.fragment).replace(
                        "_", " "
                    )
                )
                and (allowed is None or allowed(target))
            )
        except ValueError:
            return False

    def guard(event):
        req = event["request"]
        target = req["url"]
        accept = req["method"] in {"GET", "HEAD", "OPTIONS"}
        if any(
            header["name"].lower() == "content-disposition"
            and header["value"].lower().lstrip().startswith("attachment")
            for header in event.get("responseHeaders", [])
        ):
            accept = False
        if event["resourceType"] in {"Document", "XHR", "Fetch", "EventSource"}:
            accept = accept and in_scope(target)
        elif target.startswith(("http://", "https://")):
            parsed = urlsplit(target)
            accept = accept and not _RISK.search(unquote(parsed.path + "?" + parsed.query))
            accept = accept and (allowed is None or allowed(target))
        params = {"requestId": event["requestId"]}
        if not accept:
            params["errorReason"] = "Aborted"
        cdp.send("Fetch.continueRequest" if accept else "Fetch.failRequest", params)

    def inspect(scroll=False):
        if scroll:
            page.evaluate("""async () => {
              const y = scrollY;
              if (document.documentElement.scrollHeight <= innerHeight) return;
              for (let n = 1; n <= 10; n++) {
                scrollTo({top:n * innerHeight * .9, behavior:'instant'});
                await new Promise(resolve => setTimeout(resolve, 90));
                if (scrollY + innerHeight >= document.documentElement.scrollHeight) break;
              }
              scrollTo({top:y, behavior:'instant'});
            }""")
        if settle_ms:
            page.wait_for_timeout(settle_ms)
        page.evaluate(_SETTLE)
        if not in_scope(page.url):
            raise ValueError("Out of scope")
        data = page.evaluate(_SCAN)
        if data["auth"]:
            raise ValueError("Authentication required")
        stable = re.sub(r"\b\d{1,2}:\d\d:\d\d\b", "", data["text"])
        key = (page.url, stable, data["overlays"], data["controls"])
        return _digest(repr(key)), data["controls"]

    def safe(control):
        target = control["href"]
        return (
            not control["blocked"]
            and (control["text"] or control["presentation"])
            and not _RISK.search(control["text"])
            and (not target or in_scope(target))
            and (
                (target and not target.endswith("#"))
                or control["view"]
                or control["hover"]
                or _VIEW.search(control["text"])
            )
        )

    def navigate(target):
        response = page.goto(target, wait_until="domcontentloaded", timeout=20000)
        if response and response.status >= 400:
            raise ValueError("Unavailable")
        return inspect(scroll=True)

    def visit(path):
        start = url
        for i, pair in enumerate(path):
            step = inventory.get(tuple(pair))
            if step and step["href"] and not step["href"].endswith("#"):
                start = step["href"]
                path = path[i + 1 :]
                break
        key, controls = navigate(start)
        for source, trigger in path:
            control = next((c for c in controls if c["id"] == trigger), None)
            if seen.get(key) != source or not control or not safe(control):
                raise ValueError("Parent changed")
            inventory[source, trigger] = control
            if control["href"] and not control["href"].endswith("#"):
                key, controls = navigate(control["href"])
            else:
                locator = page.locator(f'[data-sm-id="{trigger}"]')
                if control["hover"]:
                    locator.hover(timeout=2000)
                else:
                    locator.click(timeout=2000)
                key, controls = inspect()
        return key, controls

    try:
        if not in_scope(url):
            return ["start URL outside read-only scope"]
        cdp.send("Network.setBypassServiceWorker", {"bypass": True})
        cdp.on("Fetch.requestPaused", guard)
        cdp.send(
            "Fetch.enable",
            {
                "patterns": [
                    {"urlPattern": "*"},
                    {"urlPattern": "*", "resourceType": "Document", "requestStage": "Response"},
                ]
            },
        )
        page.add_init_script(_RESTRICT)
        if seen:
            try:
                root_key, _ = navigate(url)
            except Exception:
                raise ValueError("Cannot validate exploration checkpoint") from None
            if seen.get(root_key) != "index":
                raise ValueError("Source view changed since checkpoint")
            routes[url] = "index"

        budget = max_pages * 20
        while queue:
            _persist(checkpoint, url, seen, gaps, list(queue) + failed)
            if len(seen) >= max_pages or budget <= 0:
                break
            budget -= 1
            path = queue.popleft()
            parent, trigger = path[-1] if path else (None, None)
            direct = inventory.get((parent, trigger), {}).get("href", "") if path else url
            if direct in routes and not direct.endswith("#") and edge:
                edge(parent, trigger, routes[direct])
                continue
            for attempt in range(3):
                try:
                    key, controls = visit(path)
                    break
                except Exception:
                    if attempt < 2 and not page.is_closed():
                        page.wait_for_timeout(350 * (attempt + 1))
            else:
                failed.append(path)
                continue
            if direct and not direct.endswith("#") and key in seen:
                routes[direct] = seen[key]
            if key in seen:
                if seen[key] == parent:
                    gaps.append(f"{parent}/{trigger}: no visible change")
                elif edge:
                    edge(parent, trigger, seen[key])
                continue
            state = f"s{len(seen)}" if seen else "index"
            seen[key] = state
            if direct and not direct.endswith("#"):
                routes[direct] = state
            save(page, state, parent, trigger)
            for control in controls:
                if not safe(control):
                    gaps.append(f"{state}/{control['id']}: restricted or ambiguous")
                    continue
                if len(queue) >= budget:
                    gaps.append("interaction budget reached")
                    break
                pair = (state, control["id"])
                inventory[pair] = control
                queue.append(path + [pair])
        _persist(checkpoint, url, seen, gaps, list(queue) + failed)
        if queue:
            gaps.append("exploration limit reached")
        for path in failed:
            source, trigger = path[-1] if path else (None, None)
            gaps.append(f"{source}/{trigger}: unavailable or changed")
    finally:
        with suppress(Exception):
            cdp.send("Fetch.disable")
        with suppress(Exception):
            cdp.send("Network.setBypassServiceWorker", {"bypass": False})
        with suppress(Exception):
            cdp.detach()
    return gaps
