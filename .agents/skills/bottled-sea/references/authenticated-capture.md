# Authenticated browser capture

Use this only for a site the user is authorized to access. Capture a test account with sanitized records when available. The visible page may contain account data, and the local mirror will preserve the rendered content.

## Start or reuse the dedicated browser

The agent prepares the target checkout and runs the launcher itself from its Git root. Set `<skill-directory>` to the directory containing the skill's `SKILL.md`. First, run the target-preparation helper; it adds and verifies ignore rules for capture outputs and the CLI log without asking the user to edit files:

```powershell
uv run --project '<skill-directory>' --locked python `
  '<skill-directory>\scripts\prepare_target_repo.py'
```

Then start or reuse the dedicated browser:

```powershell
uv run --project '<skill-directory>' --locked --extra render python `
  '<skill-directory>\scripts\start_capture_browser.py' `
  --url 'https://app.example.com/' `
  --auth-wait-seconds 600 `
  --show-page-summary
```

`uv run` installs the skill project's dependencies. The launcher prefers installed Chrome and otherwise installs/uses Playwright Chromium. It opens a visible browser with a persistent Site Mirror profile, chooses a loopback-only remote debugging port, navigates to the requested site, and prints the CDP endpoint. It reuses that profile and its sign-in on later runs. Chrome 136 and later require a non-default user-data directory for remote debugging, which the helper provides. [Chrome remote-debugging requirements](https://developer.chrome.com/blog/remote-debugging-port).

For a task-specific Chrome profile or a fixed port expected by another local tool, pass both options to the launcher. Use an absolute path outside the target checkout and outside Chrome's everyday `User Data` directory:

```powershell
uv run --project '<skill-directory>' --locked --extra render python `
  '<skill-directory>\scripts\start_capture_browser.py' `
  --url 'https://app.example.com/' `
  --user-data-dir "$env:LOCALAPPDATA\SiteMirror\Profiles\app-example" `
  --remote-debugging-port 9222 `
  --auth-wait-seconds 600 `
  --show-page-summary
```

The launcher creates and secures the dedicated profile, binds CDP to loopback, and checks that the selected profile owns the requested port before attaching. It can also reuse a Chrome window started earlier with the same profile path and port. It refuses to attach when the port or process cannot be verified. Port `0` remains the default and lets Chrome choose a free port. A dedicated profile and CDP connection do not bypass a site's access controls, bot checks, or identity-provider rules. If Cloudflare or an identity provider blocks the browser, stop and report the limitation; do not try to evade the challenge or weaken browser security.

Do not ask the user to invoke the skill, install packages, launch Chrome, or run these commands. The profile is dedicated to Site Mirror, separate from the user's everyday browser. If common login/MFA indicators appear, the helper waits up to ten minutes while the user completes authentication; the agent continues automatically afterward. Authentication detection is heuristic. The printed title/headings summary lets the agent check for custom login pages and confirm the requested account or tenant before capture. It does not print the URL or form values. If the account or auth state is unclear, do not capture. The agent never enters or reads credentials. If the saved session is valid, the workflow proceeds without user interaction.

Use a checkout in a location other local users cannot modify. Capture folders receive a private ACL, but a shared writable checkout parent can still be renamed by another local user. The agent's target-preparation helper adds or verifies ignore rules for `web_scraper.log`, `mirrors/`, and `.site-mirror-captures/` in the target checkout before capture. The dedicated profile persists under the current user's application data so sign-in can be reused. Keep it between captures; if the user asks to retire the session, the agent can close its browser and remove that profile.

## Interactive fallback only

For normal captures use the full command in SKILL.md with the endpoint above. The commands and script-free preview behavior below apply to the legacy terminal recorder.

Run the command from the target application's Git checkout root, so the recorder checks that checkout's `.gitignore`. Use the CDP endpoint printed by the browser launcher. If you copied this skill by itself, set `<skill-directory>` to the directory containing its `SKILL.md`. The standalone project bundled in that folder supplies the CLI and Playwright dependency:

```powershell
uv run --project '<skill-directory>' --locked --extra render website-downloader `
  --capture-session `
  --url 'https://app.example.com/dashboard' `
  --destination '<target-checkout>\.site-mirror-captures\app-dashboard' `
  --cdp-endpoint '<cdp-endpoint>'
```

The helper verifies that `.site-mirror-captures/`, `mirrors/`, and `web_scraper.log` are ignored before capture. The recorder independently rejects destinations that Git does not ignore. Use a new or empty child directory for each capture.

The recorder uses Playwright's Chromium-only CDP connection to attach to the existing Chrome context. It requires exactly one tab open on the target origin, then follows popups opened from that tab; other tabs and unrelated frames are skipped. Playwright notes CDP has lower fidelity than its native browser protocol. It observes static scripts, styles, fonts, images, and media after it starts. Reload the target page after recording begins to capture its initial requests. [Playwright CDP connection details](https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp).

The agent runs the capture command in an interactive terminal/PTY and controls the tab through the recorder's own CDP connection. It should issue the commands itself; do not ask the user to pilot the terminal. Do not attach a second browser-control client to the same Chrome session while recording; it can take over the target tab's event stream. The agent can type commands in the recorder terminal:

```text
help
open /settings
links
open-link 2
reload
snapshot
checkpoint
q
```

`open` accepts only the target origin and blocks cross-origin main-frame redirects. Navigate only to routes requested by the user or clearly identified as read-only. Do not guess unfamiliar action-like routes or follow links that look like logout, delete, export, purchase, or other state-changing actions; ask first because a SaaS may change state on GET. `snapshot` reports the page title, headings, and numbered same-origin link labels; `links` lists link labels only. Use `open-link <number>` to follow a recently listed link without printing its destination. URL paths, credentials, query values, and fragments are not printed. Inspection summaries appear in the terminal and are not written to `web_scraper.log`. Automatic snapshots replace the latest file for a URL; `checkpoint` saves the current view as a separate `*-state-NNN.html` file. A blank line also saves a checkpoint. Type `q` and press Enter, or press Ctrl+C, to finish. The recorder disconnects from Chrome without closing its windows, tabs, or login session.

Fetch/XHR response bodies are skipped by default because they can contain private SaaS data. Enable `--include-data-responses` only when the user explicitly requests those bodies and understands they may contain account records. Static assets larger than 25 MiB or without a declared size are skipped by default; `--max-asset-bytes` sets another per-asset limit. The recorder writes at most 1 GiB of pages, checkpoints, and assets by default; use `--max-capture-bytes` to choose another total. External assets are also skipped unless requested. Prefer `--external-domains` with a short allowlist for the site's required CDNs. Keep the destination under the ignored `.site-mirror-captures/` directory.

## Capture interaction states and verify coverage

Inventory the signed-in sidebar and each page's visible controls. Follow read-only links, including child routes, and record what redirects, requires permissions, or stays unavailable. Check tabs, dialogs, drawers, expanded sections, and pagination separately. A page can keep the same URL while displaying a different view, so a URL crawl alone misses these states.

Use the recorder's existing browser connection or operate the visible browser while recording. Open each confirmed read-only view, wait for its content to finish loading, then save a named checkpoint and record which control opens it. Restore the default view before leaving the page so the base snapshot stays useful. Capture form screens without submitting them. If the action behind a control is unclear, inspect its label and context before using it. Do not reveal credentials or change account state to obtain a screenshot or snapshot.

The preview blocks scripts, so an original button may have no behavior offline. Add a local link to each saved interaction state and a way back to its parent page. Verify those links in the preview, confirm the intended dialog or panel content is present, and check that its CSS and directly referenced assets resolve locally. Report page coverage and interaction coverage separately, including views that require a live service, extra permissions, or an action you could not safely take.

After each capture pass, compare the local link and asset inventory with the saved states. Follow new read-only links discovered inside later states, including detail pages. For a finite list with a Next control, save each distinct page until Next is disabled, the contents repeat, or the site blocks access. Record the stopping condition. A successful request or an enabled button alone does not prove a new view was captured.

Verify offline in a clean browser context with all requests blocked except to the loopback preview. Check stylesheet and font loading, decoded images, and representative navigation at desktop and narrow widths. Captured popovers can retain pixel coordinates from the original viewport. Reposition those snapshots within the preview viewport and provide native HTML links or disclosure controls for navigation that depended on JavaScript.

## Preview and clean up

From the target repository root, serve the mirror on loopback so root-relative asset paths resolve. The preview helper is included in this skill, so it remains available when only this folder was copied. Replace `<skill-directory>` with the directory containing `SKILL.md`. The helper disables scripts and forms, denies embedded frames and page-initiated network access, and confines file access to the selected mirror directory:

```powershell
python '<skill-directory>\scripts\serve_preview.py' `
  --root '<target-checkout>\.site-mirror-captures\app-dashboard' `
  --start-page dashboard.html `
  --port 8080
```

Set `--start-page` to the HTML snapshot for the requested route (`index.html` for `/`, `dashboard.html` for `/dashboard`). Hash-router state snapshots use filenames ending in `-hash-<digest>.html`. Open the per-run URL printed by the helper. It binds only to loopback and generates an unguessable hostname under the reserved `.localhost` domain. The helper accepts requests only when the Host header matches that hostname and rejects browser cross-origin requests or requests without Fetch Metadata. It does not set cookies because browsers share cookies across ports. Never replace the printed hostname with `127.0.0.1` or serve the captured HTML with a generic server; saved app scripts could otherwise execute and read account content. The helper confines file access to the mirror, strips automatic refresh and network-hint tags, and sends a restrictive CSP with scripts, forms, and embedded frames blocked. Compressed, partial-range, oversized, unknown-size, and over-total-limit content is skipped. A capture preserves browser-visible HTML and selected static assets. It does not reproduce server accounts, APIs, permissions, or writes. Keep the capture local and out of Git.
