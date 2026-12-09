# Web Downloader & SPA Mirroring — Research, Diagnostics & Roadmap

This repository documents the evaluation, diagnostics, and architectural adaptation of website mirroring tools for modern, JavaScript-rendered Single Page Applications (SPAs) and animation-heavy websites (GSAP, Lenis, Framer Motion, Three.js).

---

## 1. Executive Summary

Downloading modern web experiences for offline reference requires executing client-side JavaScript, rendering hydrated DOM states, and capturing dynamically imported ES module chunks. 

Traditional tools (like `wget` or HTTrack) only download initial static HTML files. During our testing:
- **`websnap`** was found to be unreleased vaporware (a promotional README with no published code on npm or GitHub).
- **`ahmadibrahiim/Website-downloader`** failed on SPAs because it relies on `wget.exe`.
- **`ArchiveBox`** was investigated and found to require POSIX/Linux (`import pwd` fails on native Windows); while WSL 2 / Docker was available, the 2.8 GB container was blocked by host `C:` drive space, and ArchiveBox is architected as an archival vault (PDF/WARC/SingleFile) rather than a clean component extractor.
- **`website-downloader` (PKHarsimran)** was adapted into a **lossless SPA capture engine** via scroll choreography and live network interception, achieving functional offline parity on complex Framer/Lenis experiences.

---

## 2. Tool Evaluation & Findings

### A. websnap (`uirip/websnap`)
- **Claim:** "Modern HTTrack alternative — download entire websites, including JavaScript-rendered SPAs, for offline use."
- **Investigation:**
  - `pnpm add -g websnap` or `npm install -g websnap` installs an unrelated, abandoned package from **2014** (`websnap@1.1.2` by `geta6`) that wraps deprecated PhantomJS 1.9.2 and has **no CLI binary** (`"bin"`) field in `package.json`.
  - Upstream investigation of `https://github.com/uirip/websnap` revealed that the repository consists of **only a `README.md` file** (commit `487f3a3`, repo size 7 KB). No source code, engine, or package was ever published; it serves as promotional marketing for the closed-source `ui.rip` SaaS.
- **Conclusion:** Not usable. Defunct npm package should be uninstalled (`pnpm remove -g websnap`).

### B. ahmadibrahiim / Website-downloader
- **Path:** [`ahmadibrahiim/Website-downloader`](./ahmadibrahiim/Website-downloader/)
- **Architecture:** Node.js/Express web dashboard wrapping a local `wget.exe` binary.
- **Limitation:** `wget` cannot parse or execute JavaScript, cannot mount React/Vue/Svelte roots, and cannot trigger client-side hydration. Only static HTML is mirrored.

### C. ArchiveBox (`ArchiveBox/ArchiveBox`)
- **Investigation:**
  - Evaluated installing via `uv` on Python 3.13. All 105 dependencies installed, but invoking `archivebox` failed on native Windows due to POSIX requirements:
    ```text
    ModuleNotFoundError: No module named 'pwd'
    ```
  - WSL 2 (Ubuntu 24.04) and Docker (29.8.1) are active on the machine. However, pulling the **~2.8 GB** ArchiveBox container was blocked by host `C:` drive storage (~569 MB available).
- **Architectural Distinction:** ArchiveBox is designed as an institutional archival vault (saving static screenshots, PDFs, WARC archives, and single-file bundles). It does not produce a browsable, locally rewritten folder with cleanly separated ES modules and relative assets suited for frontend inspection or component extraction.

### D. website-downloader (PKHarsimran)
- **Path:** [`website-downloader/`](./website-downloader/)
- **Architecture:** Modern Python CLI with optional Playwright Chromium rendering (`--render-js`).
- **Environment Setup:**
  - Configured in a dedicated virtual environment via `uv`:
    ```bash
    cd website-downloader
    uv venv
    uv pip install -e ".[render,ux,fast]"
    ```
  - Reused existing Chromium binaries (`chromium-1248`) without requiring extra disk space on drive `C:`.
  - **Git Remote Secured:** Renamed `origin` to `upstream` and set push URL to `DISABLED` to prevent accidental upstream commits.

---

## 3. Test Case: `https://neiden.framer.media/`

We mirrored the high-animation Framer showcase [Neiden](https://neiden.framer.media/) (utilizing Lenis smooth scroll, Framer Motion, and WebGL noise):

```bash
uv run website-downloader `
  --url https://neiden.framer.media/ `
  --destination D:\automation workflow software agency\components-gathering\web-downloader\mirrors\neiden `
  --render-js `
  --render-wait-until networkidle `
  --render-timeout-ms 60000 `
  --download-external-assets `
  --threads 10 `
  --max-pages 1
```

- **Output:** 1 page (2.1 MB hydrated HTML) + 275 local assets in `cdn/`.
- **Serving:** Served locally at `http://localhost:8080/` via `python -m http.server 8080`.

### Root Cause Analysis: Missing Components & Broken Animations
When previewing the mirrored site at `http://localhost:8080/`, most animations were disabled and several components were missing. 

A headless browser diagnostic revealed the exact runtime failure in the browser console:

```text
CONSOLE [error]: Failed to load resource: 404 (File not found) -> .../Eth2SK8qN.CHvKI1Oh.mjs
CONSOLE [error]: Failed to load resource: 404 (File not found) -> .../DH46iXPy9.CXefvnvk.mjs
CONSOLE [error]: Failed to load resource: 404 (File not found) -> .../ugAzn7fEqsPmmKRMmi19TDmUs.mp4

CONSOLE [error]: TypeError: Failed to fetch dynamically imported module: .../Eth2SK8qN.CHvKI1Oh.mjs
CONSOLE [error]: Made UI non-interactive due to an error.
```

#### Why Did This Happen?
1. **IntersectionObserver Lazy-Loading:** Framer code-splits below-the-fold sections into independent `.mjs` modules and `.mp4` video files. Because Playwright loaded the page only at top scroll (`y = 0`), those observers never fired, and the browser never requested those modules during crawl time.
2. **HTML Scraper vs. JS Module Dependency Graph:** `website-downloader` only parses HTML tags (`<script>`, `<img>`, `<link>`) and CSS `url()` strings. It does not inspect dynamic `import(...)` calls inside compiled `.mjs` bundles.
3. **Framer UI Lockdown:** When React encounters a failed dynamic import for a component, its error boundary triggers a safety mechanism: **`Made UI non-interactive due to an error`**, freezing all Lenis scroll handling and Framer Motion transitions.

---

## 4. Engineering Plan: Lossless SPA Mirroring

To upgrade `website-downloader` from an HTML crawler to a **lossless modern SPA capture system**, the following modifications are planned:

```mermaid
flowchart TD
    A["Playwright page.goto()"] --> B["Live Network Interceptor: page.on('response')"]
    B --> C["Automated Scroll-Down Choreography"]
    C --> D["Trigger IntersectionObservers & Lazy Modules"]
    D --> E["Save 100% of Incoming Files to Disk Stream"]
    E --> F["Scroll Back to Top & Settle"]
    F --> G["Dump Hydrated DOM page.content()"]
    G --> H["Relative URL Rewriting & Tracker Stubbing"]
    H --> I["Lossless Offline Mirror"]
```

### Phase 1: Automated Viewport & Scroll Choreography (`render.py`)
- **Objective:** Force all lazy-loaded elements to trigger before taking the HTML snapshot.
- **Action:** In [`render.py`](./website-downloader/website_downloader/render.py), add a scroll loop prior to returning `page.content()`:
  - Incrementally scroll `window.scrollBy(0, 500)` every 150ms until reaching `document.body.scrollHeight`.
  - Pause for 1 second at the bottom to allow dynamic media and `.mjs` chunks to resolve.
  - Smoothly scroll back to `(0, 0)`.

### Phase 2: Live Network Response Interception (`page.on('response')`)
- **Objective:** Eliminate reliance on regex/HTML parsing for JavaScript code-split modules.
- **Action:** Attach an event listener directly to the Playwright browser context:
  ```python
  page.on("response", handle_response_capture)
  ```
  Every incoming response (JavaScript `.mjs`, `.wasm`, `.mp4`, `.woff2`, `.json`, API payload) will be written directly to the appropriate host directory on disk. If the browser executed it, it is guaranteed to be saved.

### Phase 3: Analytics & Tracker Stubbing
- **Objective:** Prevent missing external third-party endpoints from crashing client-side React boundaries.
- **Action:** Inject a lightweight stub in `<head>` during offline serving to intercept calls to dead tracking pixels (e.g. `window.fbq = function() {}`), preventing `TypeError` crash cascades.

### Phase 4: Validation & Health Check
- Run automated Playwright diagnostics against the resulting mirror to verify:
  - 0 unhandled `pageerror` exceptions.
  - 0 failed network requests (404s).
  - All interactive hover, scroll, and motion states active.

---

## 5. Implementation Status & Results (Complete)

- [x] **Git Remote Safeguard:** Renamed `origin` to `upstream` and disabled push capabilities (`git remote set-url --push upstream DISABLED`).
- [x] **Scroll Choreography:** Implemented `_scroll_page()` in `render.py` with smooth incremental stepping (450px intervals), 1-second settling delay at the bottom, and combined native (`window.scrollTo`) and Lenis (`window.lenis.scrollTo`) event triggers.
- [x] **Live Network Interception:** Implemented `page.on("response")` streaming in `render.py` that writes every resolved network response directly to disk, and hooked it into `crawler.py`'s asset registry.
- [x] **Tracker Stubbing:** Injected offline fallback stub (`window.fbq`, `dataLayer`) in `crawler.py` to prevent third-party tracker crash cascades.
- [x] **Unit Tests:** 49/49 passed cleanly (`pytest`).
- [x] **Live Verification against `https://neiden.framer.media/`:**
  - Mirrored to [`mirrors/neiden_lossless/`](./mirrors/neiden_lossless/) and served at `http://localhost:8081/`.
  - Captured **282 assets**, including **all 10 background `.mp4` videos** and **all dynamic `.mjs` code-split chunks** (`Eth2SK8qN.CHvKI1Oh.mjs`, `DH46iXPy9.CXefvnvk.mjs`, `JkcpHEmUV.DIG164Bz.mjs`, etc.).
  - **Zero missing module 404s.**
  - **Fatal Framer UI lockdown (`Made UI non-interactive due to an error`) eliminated.**

---

## 6. Offline Testing Observations & Hydration Insights

Comprehensive offline testing (running locally with network disconnected) revealed key behavioral dynamics in how modern Framer/React SPAs hydrate:

| Dimension | Initial Cold Load (Uncached) | Page Reload (Warm Cache) | Root Cause & Mechanism |
| :--- | :--- | :--- | :--- |
| **Hero Section Content** | Completely visible | Partially incomplete / shifted | Pre-rendered HTML snapshot holds the settled DOM state; client hydration reconciles differently once local modules mount. |
| **Entrance Animations** | Inactive / bypassed | Fully active & animated | On cold start, the static HTML renders before asynchronous `.mjs` bundles finish evaluation. On reload, modules load with 0ms disk cache latency, allowing React to mount before first paint and fire initial entrance keyframes. |
| **Interactive Scrolling** | Smooth & interactive | Smooth & interactive | Lenis smooth scroll and Framer Motion interaction loops bind successfully without triggering UI freeze boundaries. |
| **Dynamic Video Backgrounds** | Fully functional (10/10) | Fully functional (10/10) | All video payloads were captured via live response streaming and play offline from local disk. |

### Technical Takeaways

1. **Hydration Timing & Cache Latency:**
   - In modern SSG/SSR frameworks like Framer, the initial HTML contains a pre-baked DOM snapshot representing the fully revealed page.
   - When loaded without a warmed browser cache, the browser displays this static snapshot immediately while `.mjs` modules compile asynchronously in the background. Because the visual elements are already in their "final" resting positions, the entrance animation is effectively skipped.
   - On a warm reload, local module execution happens in microseconds, allowing React hydration to execute early enough in the rendering cycle to reset element states and orchestrate the entrance reveal sequence.

2. **CDN Boundary Isolation via Offline Mode:**
   - Disconnecting the network while testing local mirrors acts as an immediate boundary detector for external dependencies.
   - Assets that fail to render offline reveal exact locations where URLs were dynamically constructed in JavaScript at runtime rather than declared in static HTML attributes, pointing directly to targets for advanced AST-level rewriting or service worker proxying.

3. **Next Optimization Opportunities:**
   - **Initial State Reset:** Optionally reset initial element opacity/transform attributes in the captured DOM snapshot so that cold loads still preserve entrance choreography.
   - **Offline Service Worker / Cache-Interceptor:** Inject a lightweight service worker to map any remaining dynamic CDN requests directly to local cached files.

---

## 7. Web UI & Crawl Presets

A dedicated zero-dependency local Web UI wrapper is provided in [`website-downloader-webui/`](./website-downloader-webui/) to manage and monitor crawl jobs.

### Launching the Web UI
```powershell
.\start-webui.ps1
```
Or manually:
```bash
cd website-downloader-webui
..\website-downloader\.venv\Scripts\python run.py
```
- **Control UI (`http://127.0.0.1:8000/`):** Form interface, live SSE console logs, mirror drawer, and process controls.
- **Preview Origin (`http://127.0.0.1:8001/`):** Root-relative preview server ensuring paths like `/cdn/...` resolve identically to production without 404s.

### Crawl Presets Explained

| Preset | Max Pages | Max Depth | JS Render | External Assets | Best For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Single Page / SPA** *(Default)* | 1 | 0 | Enabled (`--render-js`) | Enabled (`--download-external-assets`) | Animation showcases, Framer/Webflow/React landing pages, WebGL/Three.js sites. Triggers full scroll choreography. |
| **Multi-Page Animated (10 p)** | 10 | 1 | Enabled (`--render-js`) | Enabled (`--download-external-assets`) | Multi-page templates and portfolios (e.g. Neiden with `/about-us`, `/projects`, `/contacts`). Runs JS & scroll per page. |
| **Small Site (50 p)** | 50 | 2 | Disabled | Disabled | Multi-page static websites, blogs, and documentation trees where crawling internal links fast is primary. |
| **Custom** | User-defined | User-defined | Configurable | Configurable | Tailored scrapes (e.g. bespoke depths, high concurrency, or custom timeouts). |

### Advanced Options Breakdown
- **Maximum Pages (`--max-pages`):** Total count of unique HTML pages the crawler is allowed to visit before halting.
- **Maximum Depth (`--max-depth`):** How many link clicks away from the seed URL the crawler will follow (0 = only the starting URL, 1 = starting URL + directly linked pages).
- **Asset Concurrency (`--threads`):** Number of parallel download worker threads for images, fonts, and scripts (default: 6).
- **Render Wait Until (`--render-wait-until`):** Playwright lifecycle event to wait for before initiating scroll and DOM snapshot (`networkidle` recommended for SPAs; `load` / `domcontentloaded` for fast renders).
- **Render Timeout (`--render-timeout-ms`):** Maximum milliseconds Playwright will wait before proceeding if network requests keep streaming (default: 60,000ms).
- **Respect robots.txt (`--respect-robots`):** When enabled, parses and obeys site `robots.txt` exclusion rules (default: off).
- **Update Mode (`--update`):** Reuses the local crawl cache and avoids re-downloading unchanged assets if target folder already exists.

---

## 8. Case Study & Engineering Insights: "Unraveling" Jessa.art

During our deep-dive trials deconstructing `https://jessa.art/` into a customizable standalone template, we uncovered several core architectural patterns and crawler diagnostics crucial for modern interactive web engineering. The capture-derived template and assets are kept outside this public repository.

### 1. The Continuous Streaming `networkidle` Trap
- **Problem**: Modern sites embedding Spotify, YouTube, Firebase Realtime Database, or WebSockets keep connections perpetually open. When the crawler waited for `networkidle`, `page.goto()` hit a 60-second timeout, aborted the job, and failed to save `index.html`.
- **Solution**: In [`render.py`](./website-downloader/website_downloader/render.py), wrapped `page.goto()` in a try/except that catches `networkidle` timeouts and falls back gracefully to the current rendered DOM state (`page.content()`) rather than terminating.

### 2. Two-Tier Shell Architecture
- **Pattern**: Award-winning creative sites often separate the browser experience into:
  1. An **Outer Shell (`index.html`)**: Hosts persistent UI (floating music player, decoded tab title loop) that must not restart on navigation.
  2. An **Inner Application (`app.html`)**: Holds the interactive canvas, pages, routing, and tools inside an `<iframe>`.
- **Communication Bridge**: The shell and inner iframe synchronize via `window.postMessage` (`jw-night` for dark mode, `host:nav` for URL hash updates, and `jw-theme` for color palettes).
- **Key Takeaway**: When creating customizable templates from downloaded sites, maintaining this decoupled postMessage bridge prevents audio playback from resetting during page navigation.

### 3. Static Hosting Filename Normalization
- **Challenge**: Standard static web servers (Vercel, GitHub Pages, Netlify, `python -m http.server`) do not understand query-string filename hashes produced by crawlers (e.g. `app-qc449ff83e1.html`, `play-q993a9a0c3e.js`).
- **Solution**: Decoupled templates must have their filenames normalized to clean standards (`app.html`, `play.js`, `night.js`) with all relative links updated, while the web UI preview server uses query-hash glob fallbacks.

### 4. Zero-Dependency Offline NoSQL Mock Stores
- **Pattern**: Interactive features like guestbooks and canvas comment pins depend on live cloud databases (Firebase, Supabase). In a downloaded mirror or local template, visitors lack write access.
- **Solution**: Implemented an offline-first `localStorage` mock store (`canvas_guestbook_notes` and `canvas_comments_<pageKey>`) seeded by a local snapshot. Visitors can add notes and drop comments offline without any backend requirement.

### 5. Canvas Coordinate Physics & Structural Wrapping
- **Discovery**: The interactive canvas tools (Pen, Frame, Text, Move, Sticker, Comments) anchor themselves to HTML elements using structural wrappers (`.slot`, `.tag`, `.box`).
- **Insight**: Content creators can replace all text, images, videos, and headings inside the `.content` container without breaking the canvas physics, auto-typing greeting, or dragging mechanics.

### 6. Semantic CSS Token Theming
- **Implementation**: Handcrafted 3 cohesive Japanese stationery palettes (**Blush Rose**, **Sage Matcha**, and **Nordic Dune**) activated via a bottom-right floating Mini Theme Bar and `html[data-theme="..."]`.
- **Insight**: Centralizing visual identity into semantic CSS variables (`--paper`, `--ink`, `--blush`, `--pink`, `--mint`, `--butter`) enables instantaneous theme transitions across the entire canvas and outer shell with zero JavaScript overhead.



