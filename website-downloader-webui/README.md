# Website Downloader Web UI

A lightweight, zero-dependency local Web UI wrapper for [`website-downloader`](../website-downloader).

## Features
- **Lowest CPU & RAM Footprint:** Uses a single Python process running two lightweight Uvicorn servers via `asyncio.gather`. No Node.js, no npm build steps, no external CDN dependencies.
- **Root-Relative Previewing (:8001):** Mirrored sites are served at the origin root (`http://127.0.0.1:8001/`), guaranteeing that root-relative assets (`/cdn/...`, `/assets/...`) resolve seamlessly.
- **Single Page & Multi-Page Animated Presets:** Configured specifically for modern animation-heavy frameworks (Framer Motion, Lenis, GSAP, Three.js) with `--render-js` and `--download-external-assets` enabled, covering both 1-page landing showcases and 10-page multi-page templates.
- **Live SSE Log Streaming:** Real-time console logs streamed directly to a dark-mode browser console with autoscroll and copy actions.
- **Safe Process Termination:** Full process tree cleanup on Windows using `taskkill /F /T` and `psutil` to prevent orphaned Chromium processes.
- **Security Confinement:** Loopback only (`127.0.0.1`), per-launch CSRF token, zero CORS headers, and strict filesystem path confinement.

## Quick Start

Activate the Python virtual environment and run `run.py`:

```bash
cd website-downloader-webui
..\website-downloader\.venv\Scripts\python run.py
```

- **Control UI:** `http://127.0.0.1:8000/` (or auto-allocated port)
- **Preview Origin:** `http://127.0.0.1:8001/`
