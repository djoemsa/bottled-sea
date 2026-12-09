# PRD: Local Web UI for `website-downloader`

**Version:** 0.4  
**Date:** 2026-10-16  
**Scope:** Personal, local-only companion project; not intended for upstream contribution

### Changes from v0.3

- **External Assets:** Promoted `--download-external-assets` to essential controls (§7.1) and defaulted to **on** for Single page preset (required for modern Framer/SPA CDN modules and fonts).
- **Universal Invocation:** Fixed subprocess execution to `[sys.executable, "-m", "website_downloader", ...]` to avoid Windows venv `.exe` shim lookup bugs (§8.1, §17).
- **Dynamic Preview Serving:** Specified custom dynamic ASGI file responder in `preview.py` instead of static `app.mount` since `preview_state.selected` switches at runtime (§9.2).
- **MIME Enforcement:** Made `mimetypes.add_type("application/javascript", ".mjs")` mandatory on startup for Windows native ES module support (§9.2).
- **Log Containment:** Set subprocess `cwd` to `logs/` to prevent hardcoded `web_scraper.log` pollution (§8.1).
- **Resolved Open Decisions:** Confirmed CLI bounds, unlimited depth syntax (omit `--max-depth`), and preflight caching via source audit (§17).

## 1. Summary

Build a small local web UI around the existing [`website-downloader`](https://github.com/PKHarsimran/website-downloader) CLI. The user enters a URL and crawl options, starts a job, watches live logs, can cancel the job, and previews the resulting mirror in a browser.

The crawler remains unchanged. The UI launches the CLI as a subprocess and manages its lifecycle. The app is designed for one user on one machine, with Windows as the primary platform and Linux support as a secondary target.

## 2. Goals

- **G1:** Start a mirror job from a browser form without using the terminal for routine runs.
- **G2:** Show CLI output promptly while a job is running.
- **G3:** Cancel a job and terminate its child-process tree as reliably as practical.
- **G4:** Preview a mirror (current or older) on a separate local origin from the control UI.
- **G5:** Keep all UI code outside the upstream clone so upstream updates remain easy to pull.
- **G6:** Use Python and vanilla HTML/CSS/JavaScript. No Node.js, frontend build step, or CDN dependency.
- **G7:** Keep idle work low: no background polling and no unnecessary services.

## 3. Non-goals for v1

- Multi-user access, authentication accounts, LAN access, or deployment to a public server.
- Database, Redis, Celery, Docker, or a general-purpose job queue.
- Reimplementing crawler logic or importing crawler internals.
- Login automation, cookies, or custom request headers.
- Accurate percentage progress. The initial UI displays logs and job status only.
- ZIP/WARC export, multiple start URLs, or elaborate job-history management.
- A guarantee that forcibly killing the UI process can never leave an orphaned browser process. That requires stronger OS-level supervision and is deferred.

## 4. Architecture decisions

| Decision | Choice | Reason |
|---|---|---|
| Backend | FastAPI + Uvicorn | Small Python-only local API. |
| Frontend | One static HTML file with vanilla CSS/JS | No build system, offline-friendly, easy to maintain. |
| CLI execution | Separate subprocess | Prevents a long crawl from blocking the web server and isolates crawler crashes. |
| Logs | Server-managed ring buffer plus per-job log file | Supports live viewing, reconnects, and refresh during a run. |
| Live updates | Server-Sent Events (SSE) | One-way log/status streaming is sufficient. |
| Concurrency | One active job at a time | Simpler process management and predictable resource use. |
| Preview | Separate app/port bound to loopback, same process as the control app | Separate origin for downloaded JavaScript; shared in-memory selection state without IPC. |
| Storage | In-memory job metadata; logs and mirrors on disk | Enough for a personal v1 without a database. |
| Styling | Plain CSS | Works offline and avoids a CDN dependency. |

Do not use idle RAM estimates such as "25-35 MB" as a design requirement. Measure actual usage on the target machine; Playwright/Chromium will dominate resource use when rendering is enabled.

## 5. User workflow

1. Start the UI using a documented command.
2. Enter a target URL, select a preset, and optionally open advanced controls.
3. Start the job. The UI validates the request and returns a clear error if invalid or if another job is active.
4. View live log output, status, elapsed time, and the output folder name.
5. Cancel the job if needed.
6. When the job finishes successfully, click **Preview** to open the mirror in a new tab. If the mirror has no `index.html`, the UI says preview may not work.
7. To view an older mirror, pick it from the mirrors list and click **Preview**.
8. Refreshing the control page during a job restores the current job status and available log history.

## 6. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Form to submit one URL and the essential crawl options. | Must |
| FR-2 | Validate inputs on the server and construct a CLI argument list; never use `shell=True`. | Must |
| FR-3 | Launch the installed `website-downloader` CLI in a subprocess using the intended Python environment. | Must |
| FR-4 | Stream merged stdout/stderr to the browser promptly, with UTF-8-safe process output. | Must |
| FR-5 | Permit only one active job. A second start returns HTTP `409 Conflict` with a clear message. | Must |
| FR-6 | Track job states: `running`, `succeeded`, `failed`, and `cancelled`. A job also carries a `warnings` list (see FR-17). No `queued` state, since jobs do not queue. | Must |
| FR-7 | Provide a Cancel action that requests termination of the full process tree and records the final state. | Must |
| FR-8 | Refreshing the page restores the active job and replays log history without avoidable duplicates. | Must |
| FR-9 | Preview opens the selected mirror in a new tab through the separate preview app. | Must |
| FR-10 | On graceful server shutdown, terminate any active CLI process and wait for cleanup. | Must |
| FR-11 | Preflight reports whether the CLI is available and whether optional Playwright rendering works. The renderer check launches headless Chromium (launch, open blank page, close) in a separate short-lived subprocess with a timeout of about 15 s, and caches the result. Importing the `playwright` package alone does not count as a pass. | Must |
| FR-12 | Use a unique output folder by default. If a chosen folder already exists, require an explicit choice: select another folder or use update mode (`--update`). Never overwrite silently. | Must |
| FR-16 | Mirror listing: list existing folders under the mirrors directory (name, modified time, has-`index.html` flag) so any of them can be selected for preview, including mirrors from earlier UI sessions. | Must |
| FR-17 | Job outcome rules: `succeeded` requires CLI exit code `0` **and** a non-empty output folder. Exit `0` with an empty or missing output folder is `failed` with the message "no output produced". Non-zero exit is `failed`. If the job succeeded but `index.html` is missing at the mirror root, keep `succeeded` and add a warning: "No index.html at mirror root; preview may not work." Download success and preview success are separate outcomes. | Must |
| FR-13 | Show the job's status, URL, output folder, elapsed duration, warnings, and a copyable output path. | Should |
| FR-14 | Basic in-memory history of recent jobs for the current UI process. | Should |
| FR-15 | Advanced CLI options are hidden by default and added only after the core workflow is stable. | Should |

## 7. UI and CLI controls

The M0 verification step must confirm the installed CLI's actual `--help` output before implementing the form. Keep the CLI mapping in one place in the code; do not scatter flag strings across route handlers and frontend code.

### 7.1 Essential controls

Defaults below were recorded from a review of the current upstream CLI source: `--max-pages 50`, `--threads 6`, `--page-threads 1`, `--delay 0.0`, `--respect-robots` opt-in; `--render-wait-until` and `--render-timeout-ms` exist. M0 re-confirms them against the installed version; if they differ, update this table.

| Control | CLI mapping | Initial UI behavior |
|---|---|---|
| Target URL | `--url <url>` | Required; allow only `http` and `https`; reject whitespace and malformed URLs. |
| Preset | Maps to limits below | **Single page / SPA** and **Small site** presets; **Custom** exposes explicit limits. |
| Maximum pages | `--max-pages` | **Single page preset passes `--max-pages 1` explicitly**, never relying on the CLI default (50). Small site preset uses `50`, also passed explicitly. Bounds: `>= 1`. |
| Maximum depth | `--max-depth` | **Single page preset passes `--max-depth 0` explicitly** (0 = starting URLs only). Omit flag for unlimited depth. |
| Output folder | `--destination <path>` | Generate a safe host-derived name plus timestamp; allow user editing. Resolve path and ensure it remains inside the configured mirrors directory. |
| Render JavaScript | `--render-js` | Off by default; disabled with a useful hint if the FR-11 preflight fails. Default **on** for Single page / SPA preset. |
| Render wait condition | `--render-wait-until` | Only enabled when rendering is on. Allowed values: `commit`, `domcontentloaded`, `load`, `networkidle` (default `networkidle`). |
| Render timeout | `--render-timeout-ms` | Optional advanced control. Bounds: `>= 1` ms (default 30000). |
| Download external assets | `--download-external-assets` | **Crucial for modern SPAs/Framer.** Default **on** for Single page / SPA preset so CDN modules (`.mjs`), fonts, and videos are captured locally. |
| Asset concurrency | `--threads` | Default from CLI (6); bounded UI range (`>= 1`). |
| Page concurrency | `--page-threads` | Default from CLI (1). Locked to `1` while JavaScript rendering is enabled. |
| Request delay | `--delay` | Default from CLI (0.0); validate numeric bounds (`>= 0.0`). |
| Respect robots.txt | `--respect-robots` | **Default off, matching the CLI.** Label: "Respect robots.txt (CLI default: off)". Pass the flag only when checked. |

The CLI has separate controls for asset-download concurrency (`--threads`) and HTML page-fetch concurrency (`--page-threads`). Do not combine them into one generic "threads" slider.

Do not pass `--progress`. It is a Rich terminal dashboard, unsuitable for a piped log stream.

### 7.2 Advanced controls: defer until needed

Potential later controls: `--sitemap`, repeatable `--exclude`, `--external-domains`, `--max-asset-bytes`, `--user-agent`, `--update`, and `--zip-output`.

Only add a control after confirming the flag exists and defining sensible validation, defaults, and help text. Cookies and custom headers are out of scope for v1. (Exception: `--update` is reachable in v1 through the FR-12 existing-folder choice.)

### 7.3 Log pane

- Monospace console with clear running/succeeded/failed/cancelled state and any warnings.
- Merge stdout and stderr and strip ANSI escape sequences before display.
- Auto-scroll during normal viewing; pause auto-scroll when the user scrolls upward.
- Copy-log action.
- Cap rendered DOM lines (for example, 5,000) to avoid browser-memory growth; the server-side log file may be longer.
- Show an explicit message if the process exits without emitting output.

### 7.4 Mirrors list and preview controls

- List from `GET /api/mirrors`, newest first, with a badge when `index.html` is missing.
- **Preview** button on each row and on the finished job.
- Folders belonging to the currently running job are listed as "in progress" and cannot be selected.

## 8. Process management and logs

### 8.1 Launching the CLI

- **Universal invocation:** Launch as `[sys.executable, "-m", "website_downloader", *args]`. This is completely platform-independent, guarantees execution in the exact same Python interpreter that is running the FastAPI server, and eliminates Windows virtualenv `.exe` shim path resolution failures.
- Launch with an argument list, not a shell command string (`shell=False`).
- Set child working directory `cwd` to `logs/` (or dedicated logs folder) so that `configure_logging()`'s default `web_scraper.log` does not clutter the project root.
- Set `PYTHONUNBUFFERED=1`, `PYTHONUTF8=1`, and `PYTHONIOENCODING=utf-8` for the child environment to prevent output buffering and encoding errors on Windows.
- Merge stderr into stdout and read output incrementally line by line.
- Do not pass `--progress`.
- Avoid running Uvicorn with `--reload` in the first version. Confirm Windows asyncio subprocess compatibility in M0; use the default Proactor-capable event loop or a reader-thread approach if needed.

### 8.2 Cancellation

- Set `cancel_requested` before sending termination signals so the final state is interpreted correctly.
- **Windows:** use `psutil` to terminate descendants and the parent, with `taskkill /F /T /PID <pid>` as a fallback if appropriate. Test with rendering enabled.
- **POSIX:** launch the child in a new session/process group; send `SIGTERM` to the group, wait up to 5 seconds, then send `SIGKILL` if necessary.
- Drain remaining output, wait for process exit, and then mark the job `cancelled`.
- Test graceful shutdown separately from user cancellation.
- Do not claim that a forced crash or kill of the UI server guarantees child cleanup. A Windows Job Object with kill-on-close may be added later if testing shows it is necessary.

### 8.3 Log storage and SSE

- Keep a per-job ring buffer in memory and append each line to `logs/<job_id>.log`.
- Assign every log line a monotonically increasing event ID.
- SSE sends log, status, and completion events; emit a heartbeat comment about every 15 seconds.
- On SSE auto-reconnect, honor `Last-Event-ID` and replay newer lines.
- On full page refresh, the client must request the job detail and reconnect with an explicit `?after=<id>` parameter (use `0` or omit it to replay everything retained). Do not assume `EventSource` remembers an event ID across a full page reload.
- Avoid duplicates when replaying the buffer and resuming the stream.

### 8.4 Job completion

When the process exits, in this order:

1. If `cancel_requested`: state `cancelled`.
2. Else if exit code is non-zero: `failed`, record the exit code.
3. Else if the output folder is missing or empty: `failed`, message "no output produced".
4. Else: `succeeded`. If `index.html` is not at the mirror root, append the warning from FR-17.

## 9. Preview design

The preview app binds to `127.0.0.1:8001` and exposes no control API. The control UI binds to `127.0.0.1:8000`.

### 9.1 Shared state

`run.py` starts both apps **in one Python process**: two `uvicorn.Server` instances (one per app, each with its own `Config`) run together under `asyncio.gather`. They share one small in-memory object, for example:

```python
class PreviewState:
    selected: str | None   # folder name under MIRRORS_DIR, or None
```

- The control app sets `selected` via `POST /api/preview/select` (protected by SEC-2). The request body names a folder; the server validates it against the mirrors directory and rejects the active job's folder.
- The preview app reads `selected` on every request. It never writes it.
- On startup `selected` is `None`; the preview app returns a plain "No mirror selected" page with status `404`.
- No file or IPC mechanism is used. If the apps are ever split into separate processes, that requires a new design.

### 9.2 Serving

Serve the selected mirror at the preview origin's root rather than under a `/<folder>/` prefix. Many sites use root-relative links such as `/assets/app.js`, which break when mounted under a subpath. The Preview button opens `http://127.0.0.1:8001/` in a new tab.

Requirements:

- **Dynamic ASGI File Serving:** Standard Starlette/FastAPI `StaticFiles(directory=...)` is immutable after startup. Therefore, `preview.py` must use a dynamic route handler (e.g. `@app.get("/{path:path}")` returning `FileResponse`) or custom ASGI router that evaluates `PreviewState.selected` per request.
- Preview only folders inside the configured mirrors directory.
- Resolve filesystem paths and reject traversal or symlinks that escape the selected mirror.
- Serve directory requests using `index.html` where appropriate.
- If the mirror has no root `index.html`, the root URL returns a simple listing or a clear message rather than an opaque 404.
- **Mandatory `.mjs` MIME Mapping:** Python's standard `mimetypes` on Windows frequently defaults `.mjs` to `text/plain`, causing Chromium to reject dynamic imports. `mimetypes.add_type("application/javascript", ".mjs")` must be called at preview server initialization.
- Do not expose job-control routes, logs, or administrative endpoints on the preview app.
- Switching the selected mirror takes effect immediately for new requests; the user may need to reload open preview tabs.
- The preview port is a separate origin from the control UI, but it is not a complete security sandbox. Mirrored JavaScript remains untrusted code and may make network requests from the user's browser or to other localhost services.

## 10. Security requirements

This tool fetches URLs and writes files locally, then serves third-party HTML and JavaScript. Keep the security controls small but real.

- **SEC-1: Loopback only.** Bind both apps to `127.0.0.1`. Do not expose a LAN-binding option in v1.
- **SEC-2: Local request protection.** Validate the `Host` header against the expected local host/port values; require the control UI's exact `Origin` on state-changing requests; require JSON content type; and use a random per-launch token sent in a request header. Reject requests with unexpected or absent values where the UI normally supplies them. **Do not add CORS middleware and do not emit any `Access-Control-*` response headers on either app.** Mirrored JavaScript on `:8001` can send simple cross-origin requests to `:8000`; the Origin, content-type, and token checks must block the state-changing ones, and the absence of CORS headers stops it from reading responses. CORS is not a CSRF defense on its own.
- **SEC-3: No shell execution.** Pass subprocess arguments as a list. Validate each field independently. A URL scheme check alone is not a complete defense against argument injection; also reject values that begin with `-` where a non-URL value is expected, and build the destination path on the server.
- **SEC-4: Path confinement.** Restrict output folder names to a safe character set, reject Windows reserved names and invalid path forms, resolve the resulting path, and verify it stays within the configured mirrors directory. Repeat confinement checks for preview requests and for `POST /api/preview/select`.
- **SEC-5: Preview separation.** Do not set authentication cookies for the control UI. A different port is a different origin, but browser cookies are not scoped by port; do not treat the port boundary as cookie isolation.
- **SEC-6: Network reach.** The downloader can potentially reach localhost, private IP ranges, or intranet services. Document this behavior. A private-network blocklist is optional later because downloading local staging sites may be intentional.
- **SEC-7: Resource bounds.** Limit page count, depth, and concurrency to validated ranges; permit only one active job.
- **SEC-8: No silent overwrite.** Never overwrite an existing destination without an explicit user choice.

Cookies and custom headers are out of scope for v1. If added later, avoid logging secrets, prefer protected temporary files over command-line arguments where supported, and delete temporary files after the job.

## 11. API outline

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Serve the UI (with the per-launch token injected). |
| `GET` | `/api/config` | Return preflight results (CLI, renderer), CLI-derived defaults, mirrors directory display path, preview URL, and current preview selection. |
| `POST` | `/api/jobs` | Validate and start one job; return `201`, `409` if busy, or `422` for invalid input. |
| `GET` | `/api/jobs` | Return recent in-memory job history. |
| `GET` | `/api/jobs/{id}` | Return job status, warnings, and metadata. |
| `GET` | `/api/jobs/{id}/events` | Stream job logs and state through SSE; supports `?after=<id>` and `Last-Event-ID`. |
| `POST` | `/api/jobs/{id}/cancel` | Request cancellation. |
| `GET` | `/api/mirrors` | List folders in the mirrors directory: name, modified time, `has_index`, `in_progress`. |
| `POST` | `/api/preview/select` | Set the preview app's selected mirror (shared state, §9.1). Body: `{ "folder": "<name>" }`. Protected by SEC-2. Returns `422` for invalid or active-job folders. |

The preview app on port `8001` serves files only and has no `/api/*` routes.

## 12. Project layout

Keep the UI in a sibling directory, not inside the upstream clone, to minimize pull conflicts:

```text
projects/
  website-downloader/          # upstream clone; leave package code untouched
  website-downloader-webui/    # personal companion project
    webui/
      app.py                   # control API and app setup
      jobs.py                  # job model, subprocess lifecycle, logs
      validation.py            # input validation and path checks
      preview.py               # static preview app + PreviewState
      run.py                   # one process: starts both servers, owns shared state
      static/
        index.html             # UI, inline CSS/JS
    mirrors/                   # generated mirrors; gitignored
    logs/                      # per-job logs; gitignored
    README.md
```

Install the CLI into the same virtual environment as the UI (`pip install -e ../website-downloader`, plus `".[render]"` if rendering is wanted). Implementation may use fewer files if that keeps the code simpler. Do not create abstractions solely to match this layout.

## 13. Non-functional requirements

- **NFR-1: Idle use.** No background polling; measure idle CPU/RAM instead of promising fixed figures.
- **NFR-2: Live logs.** Logs should appear within about 1 second after the child emits a line, under normal local conditions.
- **NFR-3: Cancellation.** User cancellation should terminate the child process tree promptly, with a target of under 5 seconds where the OS and child state permit it. Test the render-enabled case.
- **NFR-4: Offline UI.** No CDN assets or web fonts.
- **NFR-5: Resilience.** The control server survives a non-zero CLI exit, malformed output, a missing optional renderer, and a hung or failing renderer preflight.
- **NFR-6: Dependencies.** Add only what is needed. Initial additions are `fastapi`, `uvicorn`, and `psutil`, plus the existing CLI environment/dependencies.
- **NFR-7: Platforms.** Windows 10/11 first; Linux supported. macOS is best-effort unless it becomes a requirement.

## 14. Milestones

### M0: Verify the environment and CLI

- Run `website-downloader --help` from the intended environment.
- Record actual supported flags and defaults; compare with §7.1 and update it before building controls.
- Verify how to locate and invoke the installed console script on Windows and POSIX.
- Test that output streams incrementally when stdout/stderr are piped, including Unicode.
- Test Windows asyncio subprocess support without `--reload`.
- Prototype the renderer preflight: launch headless Chromium via Playwright, open a blank page, close; measure time; test the failure path when Chromium is not installed (`playwright install chromium` not run).
- Prototype two `uvicorn.Server` instances in one process with a shared `PreviewState`.

**Exit check:** the CLI command, flag mapping, defaults, subprocess strategy, preflight method, and two-server setup are known and tested.

### M1: Core job workflow

- Build the basic form and server validation.
- Start one CLI subprocess, stream logs through SSE, display status, and reject a second job with `409`.
- Apply the FR-17 / §8.4 completion rules, including warnings.
- Implement cancellation and graceful-shutdown cleanup.
- Restore current job state and replay logs after page refresh using `?after=<id>`.

**Exit check:** a simple static-site job succeeds; logs stream live; failure, cancelled, and no-output states are accurate.

### M2: Preview and hardening

- Add the preview app, `GET /api/mirrors`, `POST /api/preview/select`, and the mirrors list in the UI.
- Test root-relative assets, directory indexes, missing-`index.html` behavior, and `.mjs` MIME handling.
- Add loopback binding, Host/Origin/token validation, no-CORS checks, output path confinement, and no-overwrite behavior.
- Test cancellation while `--render-js` is active and confirm whether any Chromium processes remain.

**Exit check:** an older mirror previews correctly, control endpoints are unavailable on the preview app, and the security/path tests pass.

Presets beyond Single page / Small site, richer history, exports, cookies, and advanced options are not release blockers for v1.

## 15. Acceptance criteria

- **AC-1:** The Single page preset downloads a test static site into the selected destination, passes `--max-pages 1 --max-depth 0`, and finishes `succeeded`.
- **AC-2:** Log lines appear as the CLI emits them, including Unicode; output is not dumped only at process exit.
- **AC-3:** A second start during an active job returns `409` and the UI explains that a job is already running.
- **AC-4:** Refreshing the control page during a job restores the status and replays logs via `?after=<id>` without obvious duplication or gaps within retained history.
- **AC-5:** Cancelling a render-enabled job terminates the CLI and its Chromium/Playwright descendants in the normal tested case.
- **AC-6:** Preview opens on `127.0.0.1:8001` and serves the selected mirror from the origin root.
- **AC-7:** The preview app exposes no job-control API or log endpoints.
- **AC-8:** Requests with an unexpected `Host` or `Origin`, or without a valid per-launch token, are rejected for state-changing actions.
- **AC-9:** Invalid folder names, traversal paths, Windows reserved names, unsupported URL schemes such as `file:///`, and malformed URLs are rejected.
- **AC-10:** Graceful UI shutdown terminates the active CLI process. Forced-kill cleanup is documented as not guaranteed unless stronger OS-level supervision is implemented.
- **AC-11:** Page concurrency is locked to `1` when JavaScript rendering is enabled.
- **AC-12:** An existing output destination is never overwritten without explicit user choice.
- **AC-13:** `GET /api/mirrors` lists mirrors created in earlier UI sessions; selecting one and clicking Preview serves it at `http://127.0.0.1:8001/`.
- **AC-14:** A job with exit code `0` and an empty output folder ends `failed`. A job with exit code `0`, non-empty output, and no root `index.html` ends `succeeded` with the preview warning.
- **AC-15:** Neither app returns any `Access-Control-*` header, and neither registers CORS middleware.
- **AC-16:** With Chromium not installed, preflight reports the renderer as unavailable, the Render JavaScript control is disabled with a hint, and the server keeps running. A hung preflight is killed at its timeout.
- **AC-17:** `POST /api/preview/select` rejects folders outside the mirrors directory, nonexistent folders, and the currently running job's folder.
- **AC-18:** Respect robots.txt is unchecked by default; the CLI receives `--respect-robots` only when the box is checked.

## 16. Deferred work

Consider these only after v1 works end to end:

- Cookies and custom headers, including secure temporary-file handling and secret redaction.
- More advanced CLI flags and multiple start URLs.
- ZIP/WARC output and downloadable archives.
- Progress counters, but only if log output is stable enough to parse reliably; otherwise request machine-readable progress upstream.
- Windows Job Object with kill-on-close if tests show process-tree cleanup is insufficient.
- Optional blocking of private IP ranges.
- Persistent history across server restarts.
- Per-job preview ports or path-prefix preview, if serving a single selected mirror at root becomes limiting.

## 17. Open decisions (Audit Resolutions)

All open decisions were audited directly against [`website_downloader/cli.py`](./website-downloader/website_downloader/cli.py) and [`paths.py`](./website-downloader/website_downloader/paths.py):

1. **Invocation Strategy:** Use `[sys.executable, "-m", "website_downloader", *args]`. Eliminates PATH lookup and Windows `.exe` shim dependency.
2. **`--url` & `--destination` Syntax:** `--url <url>` (can repeat); `--destination <path>` sets output root. If folder exists without `--update`, the crawler merges/overwrites. UI rejects existing folders unless `--update` is explicitly toggled (FR-12).
3. **Exact Bounds:** Confirmed in `validate_args()`: `max_pages >= 1`, `max_depth >= 0`, `threads >= 1`, `page_threads >= 1`, `delay >= 0.0`, `render_timeout_ms >= 1`.
4. **Unlimited Depth:** Omit `--max-depth` completely (defaults to `None` in `cli.py`, which means unbounded depth). For Single page preset, pass `--max-depth 0`.
5. **Platform Target:** Windows 11 first using portable `pathlib.Path` logic so Linux compatibility remains intact.
6. **Preflight Timing:** Launch headless Chromium asynchronously during server `lifespan` startup, cache result in-memory for `GET /api/config`.

---

## Implementation principle

Build the shortest path first: **submit URL, run CLI, see live logs, cancel safely, preview mirror**. Keep safety and process lifecycle work in v1; defer convenience features until this path is reliable.

## Three final notes
1. Preview selection is global. Selecting mirror B changes what 127.0.0.1:8001 serves for every open preview tab. Acceptable for v1, but make this limitation clear in the UI.
2. Verify CLI behavior before building controls. Keep CLI argument construction isolated in `validation.py` / `jobs.py`.
3. Clean up FR numbering. FR-16 and FR-17 appear before FR-13 through FR-15. Minor documentation polish, not a blocker.
