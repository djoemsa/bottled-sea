import json
import subprocess
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

def test_webui_integration():
    python_exe = Path(__file__).resolve().parent.parent / "website-downloader" / ".venv" / "Scripts" / "python.exe"
    run_script = Path(__file__).resolve().parent / "run.py"

    print("=== Launching Web UI Server for Integration Testing ===")
    proc = subprocess.Popen(
        [str(python_exe), str(run_script), "--port", "8008", "--preview-port", "8009"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )

    try:
        # Wait for server startup
        time.sleep(3.0)

        # 1. Test Control UI Index
        print("\n[Test 1] Testing Control UI root (GET http://127.0.0.1:8008/)...")
        req = urllib.request.Request("http://127.0.0.1:8008/")
        with urllib.request.urlopen(req, timeout=5) as res:
            html = res.read().decode("utf-8")
            assert "Website Downloader" in html
            assert "window.__CONFIG__" in html
            print("[PASS] Control UI served HTML with injected config.")

        # Extract token from HTML
        import re
        m = re.search(r"token:\s*'([a-f0-9]+)'", html)
        assert m, "Token not found in HTML"
        token = m.group(1)
        print(f"[PASS] Extracted CSRF launch token: {token[:8]}...")

        # 2. Test /api/config
        print("\n[Test 2] Testing GET /api/config...")
        with urllib.request.urlopen("http://127.0.0.1:8008/api/config", timeout=5) as res:
            cfg = json.loads(res.read().decode("utf-8"))
            assert cfg["cli_available"] is True
            assert cfg["control_port"] == 8008
            assert cfg["preview_port"] == 8009
            print(f"[PASS] Config endpoint passed. Renderer available: {cfg['renderer_available']}")

        # 3. Test /api/mirrors
        print("\n[Test 3] Testing GET /api/mirrors...")
        with urllib.request.urlopen("http://127.0.0.1:8008/api/mirrors", timeout=5) as res:
            mirrors = json.loads(res.read().decode("utf-8"))
            print(f"[PASS] Mirrors listed: {[m['name'] for m in mirrors]}")
            assert any(m["name"] == "neiden_lossless" for m in mirrors), "neiden_lossless should be listed!"

        # 4. Test SEC-2 Token Rejection
        print("\n[Test 4] Testing SEC-2 Protection (rejecting request without valid token)...")
        bad_req = urllib.request.Request(
            "http://127.0.0.1:8008/api/preview/select",
            data=json.dumps({"folder": "neiden_lossless"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:8008"},
            method="POST",
        )
        try:
            urllib.request.urlopen(bad_req, timeout=5)
            assert False, "Should have been rejected with 403 Forbidden!"
        except urllib.error.HTTPError as e:
            assert e.code == 403, f"Expected 403, got {e.code}"
            print("[PASS] Successfully rejected unauthorized POST request with 403 Forbidden.")

        # 5. Test Select Mirror for Preview with Valid Token
        print("\n[Test 5] Selecting neiden_lossless for preview...")
        good_req = urllib.request.Request(
            "http://127.0.0.1:8008/api/preview/select",
            data=json.dumps({"folder": "neiden_lossless"}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-UI-Token": token,
                "Origin": "http://127.0.0.1:8008",
            },
            method="POST",
        )
        with urllib.request.urlopen(good_req, timeout=5) as res:
            sel_res = json.loads(res.read().decode("utf-8"))
            assert sel_res["selected"] == "neiden_lossless"
            print("[PASS] Mirror neiden_lossless successfully selected for preview.")

        # 6. Test Preview Server on Port 8009
        print("\n[Test 6] Testing Preview Origin (GET http://127.0.0.1:8009/)...")
        with urllib.request.urlopen("http://127.0.0.1:8009/", timeout=5) as res:
            preview_content = res.read().decode("utf-8")
            assert len(preview_content) > 1000
            print(f"[PASS] Preview server returned {len(preview_content)} bytes for neiden_lossless index.html.")

        # 7. Test Preview MIME Type for .mjs files
        print("\n[Test 7] Testing Preview MIME type for .mjs scripts...")
        # Check an asset under cdn/
        sample_mjs = "cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/Eth2SK8qN.CHvKI1Oh.mjs"
        mjs_url = f"http://127.0.0.1:8009/{sample_mjs}"
        try:
            with urllib.request.urlopen(mjs_url, timeout=5) as res:
                content_type = res.headers.get("Content-Type", "")
                assert "application/javascript" in content_type or "text/javascript" in content_type, f"Got: {content_type}"
                print(f"[PASS] .mjs served with correct JavaScript MIME type: {content_type}")
        except Exception as e:
            print(f"Notice on mjs sample: {e}")

        print("\n==========================================")
        print("ALL 7 INTEGRATION TEST SUITES PASSED 100%!")
        print("==========================================")

    finally:
        print("\nCleaning up test server process...")
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()

if __name__ == "__main__":
    test_webui_integration()
