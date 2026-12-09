import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

def test_full_crawl_job():
    python_exe = Path(__file__).resolve().parent.parent / "website-downloader" / ".venv" / "Scripts" / "python.exe"
    run_script = Path(__file__).resolve().parent / "run.py"

    print("=== Testing Full Crawl Job Workflow via Web UI Backend ===")
    proc = subprocess.Popen(
        [str(python_exe), str(run_script), "--port", "8010", "--preview-port", "8011"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )

    try:
        # Wait for server startup with retry loop
        html = None
        for _ in range(20):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8010/", timeout=1) as res:
                    html = res.read().decode("utf-8")
                    break
            except Exception:
                time.sleep(0.5)

        assert html is not None, "Server did not start up within 10 seconds!"

        import re
        token = re.search(r"token:\s*'([a-f0-9]+)'", html).group(1)

        # 2. Submit a lightweight Single Page job
        test_folder = f"test_e2e_{int(time.time())}"
        job_payload = {
            "url": "https://example.com",
            "folder_name": test_folder,
            "max_pages": 1,
            "max_depth": 0,
            "threads": 2,
            "page_threads": 1,
            "delay": 0.0,
            "render_js": False,
            "download_external_assets": False,
            "render_wait_until": "networkidle",
            "render_timeout_ms": 10000,
            "respect_robots": False,
            "update": False
        }

        print(f"\n[Test] Submitting job to download https://example.com into mirrors/{test_folder}...")
        req = urllib.request.Request(
            "http://127.0.0.1:8010/api/jobs",
            data=json.dumps(job_payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-UI-Token": token,
                "Origin": "http://127.0.0.1:8010"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as res:
            job = json.loads(res.read().decode("utf-8"))
            job_id = job["id"]
            print(f"[PASS] Job created: {job_id}, initial state: {job['state']}")

        # 3. Stream SSE events until job completes
        print(f"\n[Test] Streaming SSE events for {job_id}...")
        sse_req = urllib.request.Request(f"http://127.0.0.1:8010/api/jobs/{job_id}/events")
        with urllib.request.urlopen(sse_req, timeout=30) as sse_res:
            final_state = None
            log_count = 0
            while True:
                line = sse_res.readline().decode("utf-8")
                if not line:
                    break
                line = line.strip()
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if data in ("succeeded", "failed", "cancelled"):
                        final_state = data
                        break
                    else:
                        log_count += 1
                        print(f"  [SSE Log #{log_count}] {data}")

        print(f"\n[PASS] Job finished with final state: {final_state}")
        assert final_state == "succeeded", f"Job did not succeed! State: {final_state}"

        # 4. Check that mirror files were created
        mirrors_dir = Path(__file__).resolve().parent.parent / "mirrors"
        target_dir = mirrors_dir / test_folder
        assert target_dir.is_dir(), f"Mirror directory {target_dir} was not created!"
        assert (target_dir / "index.html").is_file(), "index.html was not created!"
        print(f"[PASS] Verified mirror files created on disk: {target_dir / 'index.html'}")

        # 5. Preview the newly downloaded mirror
        print(f"\n[Test] Selecting {test_folder} for preview...")
        sel_req = urllib.request.Request(
            "http://127.0.0.1:8010/api/preview/select",
            data=json.dumps({"folder": test_folder}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-UI-Token": token,
                "Origin": "http://127.0.0.1:8010"
            },
            method="POST"
        )
        with urllib.request.urlopen(sel_req, timeout=5) as res:
            assert json.loads(res.read().decode("utf-8"))["selected"] == test_folder

        with urllib.request.urlopen("http://127.0.0.1:8011/", timeout=5) as res:
            preview_html = res.read().decode("utf-8")
            assert "Example Domain" in preview_html
            print("[PASS] Preview origin successfully rendered Example Domain from local mirror!")

        print("\n=======================================================")
        print("END-TO-END JOB EXECUTION & PREVIEW VERIFIED 100% PASS!")
        print("=======================================================")

    finally:
        print("\nCleaning up test server process...")
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()

if __name__ == "__main__":
    test_full_crawl_job()
