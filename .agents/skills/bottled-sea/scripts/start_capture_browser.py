from __future__ import annotations

import argparse
import csv
import io
import ipaddress
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

AUTH_PATH_MARKERS = {"auth", "login", "log-in", "signin", "sign-in", "sso", "oauth"}
AUTH_TEXT_MARKERS = (
    "sign in to continue",
    "log in to continue",
    "session expired",
    "authentication required",
    "verify your identity",
    "enter your password",
    "enter the code",
    "two-factor authentication",
    "multi-factor authentication",
)
STARTUP_TIMEOUT_SECONDS = 30


def validate_target_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Target URL must be an absolute HTTP or HTTPS URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Target URL must not contain credentials")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Target URL has an invalid port") from exc
    host = parsed.hostname.casefold()
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host == "localhost" or host.endswith(".localhost")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
        raise ValueError(
            "Authenticated capture requires HTTPS outside loopback development hosts"
        )
    return url


def validate_final_url(target_url: str, current_url: str) -> str:
    if (
        urlsplit(target_url).scheme == "https"
        and urlsplit(current_url).scheme != "https"
    ):
        raise ValueError("The HTTPS target redirected to an insecure URL")
    validate_target_url(current_url)
    return current_url


def default_profile_directory(
    system: str | None = None,
    environ: dict[str, str] | None = None,
    home: Path | None = None,
) -> Path:
    system = system or sys.platform
    environ = environ if environ is not None else os.environ
    home = home or Path.home()

    if system == "win32":
        local_app_data = Path(environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        return local_app_data / "SiteMirror" / "Chrome"
    if system == "darwin":
        return home / "Library" / "Application Support" / "SiteMirror" / "Chrome"
    data_home = Path(environ.get("XDG_DATA_HOME", home / ".local" / "share"))
    return data_home / "site-mirror" / "chrome"


def default_chrome_user_data_directories() -> tuple[Path, ...]:
    home = Path.home()
    if sys.platform == "win32":
        local_app_data = Path(
            os.environ.get("LOCALAPPDATA", home / "AppData" / "Local")
        )
        return (local_app_data / "Google" / "Chrome" / "User Data",)
    if sys.platform == "darwin":
        return (home / "Library" / "Application Support" / "Google" / "Chrome",)
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    return (config_home / "google-chrome", config_home / "chromium")


def find_chrome(
    system: str | None = None,
    environ: dict[str, str] | None = None,
) -> Path | None:
    system = system or sys.platform
    environ = environ if environ is not None else os.environ
    candidates: list[Path] = []

    if system == "win32":
        for variable in (
            "LOCALAPPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "PROGRAMW6432",
        ):
            base = environ.get(variable)
            if base:
                candidates.append(
                    Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
                )
        executable_names = ("chrome.exe",)
    elif system == "darwin":
        candidates.append(
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        )
        candidates.append(
            Path.home()
            / "Applications"
            / "Google Chrome.app"
            / "Contents"
            / "MacOS"
            / "Google Chrome"
        )
        executable_names = ("google-chrome", "chrome", "chromium", "chromium-browser")
    else:
        executable_names = (
            "google-chrome",
            "google-chrome-stable",
            "chrome",
            "chromium",
            "chromium-browser",
        )

    for candidate in candidates:
        if candidate.is_file():
            return candidate
    for executable_name in executable_names:
        executable = shutil.which(executable_name)
        if executable:
            return Path(executable)
    return None


def read_active_port(profile_directory: Path) -> int | None:
    active_port_file = profile_directory / "DevToolsActivePort"
    if _is_link_or_junction(active_port_file):
        return None
    try:
        port_line = active_port_file.read_text(encoding="utf-8").splitlines()[0]
        port = int(port_line)
    except (OSError, IndexError, ValueError):
        return None
    return port if 1 <= port <= 65535 else None


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", lambda: False)
    if is_junction():
        return True
    if os.name == "nt" and path.exists():
        import ctypes

        attributes = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        return attributes != 0xFFFFFFFF and bool(attributes & 0x400)
    return False


def _has_reparse_component(path: Path) -> bool:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current /= part
        if _is_link_or_junction(current):
            return True
    return False


def _target_repository_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError("Run the browser launcher from the target Git checkout")
    return Path(result.stdout.strip()).resolve()


def validate_profile_directory(profile_directory: Path) -> Path:
    if not profile_directory.is_absolute():
        raise ValueError("The dedicated browser profile path must be absolute")
    if _has_reparse_component(profile_directory):
        raise ValueError(
            "The dedicated browser profile path must not use symbolic links or junctions"
        )
    profile_directory = profile_directory.resolve()
    repository_root = _target_repository_root()
    if (
        profile_directory == repository_root
        or profile_directory in repository_root.parents
        or repository_root in profile_directory.parents
    ):
        raise ValueError(
            "The dedicated browser profile must stay outside the target checkout"
        )
    for chrome_user_data in default_chrome_user_data_directories():
        chrome_user_data = chrome_user_data.resolve()
        if (
            profile_directory == chrome_user_data
            or profile_directory in chrome_user_data.parents
            or chrome_user_data in profile_directory.parents
        ):
            raise ValueError(
                "Use a separate dedicated profile, not Chrome's everyday user-data directory"
            )
    return profile_directory


def _windows_user_sid() -> str:
    result = subprocess.run(
        ["whoami", "/user", "/fo", "csv", "/nh"],
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Could not determine the current Windows user for profile permissions"
        )
    rows = list(csv.reader(io.StringIO(result.stdout)))
    sid = rows[0][-1] if rows and rows[0] else ""
    if not sid.startswith("S-1-"):
        raise RuntimeError("Could not determine the current Windows user SID")
    return sid


def _restrict_profile_permissions(profile_directory: Path) -> None:
    if os.name == "nt":
        commands = (
            ["icacls", str(profile_directory), "/reset", "/T", "/C"],
            [
                "icacls",
                str(profile_directory),
                "/inheritance:r",
                "/grant:r",
                f"*{_windows_user_sid()}:(OI)(CI)F",
                "/T",
                "/C",
            ],
        )
        for command in commands:
            result = subprocess.run(
                command,
                capture_output=True,
                check=False,
                text=True,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    "Could not restrict access to the dedicated browser profile"
                )
        return

    for parent in profile_directory.parents:
        if parent.exists() and parent.stat().st_mode & 0o022:
            raise RuntimeError(
                "The dedicated browser profile parent is writable by other users"
            )
    profile_directory.chmod(0o700)


def _profile_state_path(profile_directory: Path) -> Path:
    return profile_directory / ".site-mirror-browser.json"


def _browser_command_line(pid: int) -> str | bytes | None:
    if os.name == "nt":
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if not powershell:
            return None
        command = (
            f"(Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}').CommandLine"
        )
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            check=False,
            text=True,
        )
    elif sys.platform.startswith("linux"):
        try:
            return Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return None
    else:
        result = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True,
            check=False,
            text=True,
        )
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return result.stdout.strip()


def _process_uses_profile(pid: int, profile_directory: Path) -> bool:
    command_line = _browser_command_line(pid)
    if not command_line:
        return False
    return _command_line_uses_profile(command_line, profile_directory)


def _command_line_uses_profile(
    command_line: str | bytes, profile_directory: Path
) -> bool:
    arguments = _split_command_line(command_line)
    profile_argument: str | None = None
    for index, argument in enumerate(arguments):
        if argument.startswith("--user-data-dir="):
            profile_argument = argument.partition("=")[2]
            break
        if argument == "--user-data-dir" and index + 1 < len(arguments):
            profile_argument = arguments[index + 1]
            break
    if not profile_argument:
        return False
    return _normalized_path(profile_argument) == _normalized_path(
        str(profile_directory)
    )


def _split_command_line(command_line: str | bytes) -> list[str]:
    if isinstance(command_line, bytes):
        return [
            os.fsdecode(argument) for argument in command_line.split(b"\0") if argument
        ]
    if os.name != "nt":
        try:
            return shlex.split(command_line)
        except ValueError:
            return []

    import ctypes

    count = ctypes.c_int()
    command_to_argv = ctypes.windll.shell32.CommandLineToArgvW
    command_to_argv.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    command_to_argv.restype = ctypes.POINTER(ctypes.c_wchar_p)
    argv = command_to_argv(command_line, ctypes.byref(count))
    if not argv:
        return []
    local_free = ctypes.windll.kernel32.LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p
    try:
        return [argv[index] for index in range(count.value)]
    finally:
        local_free(argv)


def _normalized_path(value: str) -> str:
    normalized = os.path.normcase(os.path.normpath(os.path.expanduser(value)))
    return normalized.rstrip("\\/") or normalized


def _process_owns_loopback_port(pid: int, port: int) -> bool:
    if os.name == "nt":
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if not powershell:
            return False
        command = (
            f"Get-NetTCPConnection -State Listen -LocalPort {port} "
            "-ErrorAction SilentlyContinue | "
            "Where-Object { $_.LocalAddress -eq '127.0.0.1' } | "
            "Select-Object -ExpandProperty OwningProcess"
        )
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            check=False,
            text=True,
        )
        return result.returncode == 0 and str(pid) in result.stdout.split()

    if sys.platform.startswith("linux"):
        listening_inodes: set[str] = set()
        try:
            lines = Path("/proc/net/tcp").read_text(encoding="ascii").splitlines()[1:]
        except OSError:
            return False
        for line in lines:
            fields = line.split()
            if len(fields) < 10 or fields[3] != "0A":
                continue
            address, separator, port_text = fields[1].partition(":")
            if separator and address == "0100007F" and int(port_text, 16) == port:
                listening_inodes.add(fields[9])
        if not listening_inodes:
            return False
        try:
            descriptors = Path(f"/proc/{pid}/fd").iterdir()
        except OSError:
            return False
        for descriptor in descriptors:
            try:
                link = os.readlink(descriptor)
            except OSError:
                continue
            if link.startswith("socket:[") and link[8:-1] in listening_inodes:
                return True
        return False

    lsof = shutil.which("lsof")
    if not lsof:
        return False
    result = subprocess.run(
        [lsof, "-nP", f"-iTCP@127.0.0.1:{port}", "-sTCP:LISTEN", "-t"],
        capture_output=True,
        check=False,
        text=True,
    )
    return result.returncode == 0 and str(pid) in result.stdout.split()


def find_profile_process(profile_directory: Path) -> int | None:
    candidates: list[tuple[int, str | bytes]] = []
    if os.name == "nt":
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if not powershell:
            return None
        command = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.Name -match '^(chrome|chromium)\\.exe$' } | "
            "Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
        )
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            check=False,
            text=True,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        try:
            processes = json.loads(result.stdout)
        except json.JSONDecodeError:
            return None
        if isinstance(processes, dict):
            processes = [processes]
        for process in processes if isinstance(processes, list) else []:
            if isinstance(process, dict) and process.get("CommandLine"):
                candidates.append((int(process["ProcessId"]), process["CommandLine"]))
    elif sys.platform.startswith("linux"):
        for process_dir in Path("/proc").iterdir():
            if not process_dir.name.isdecimal():
                continue
            try:
                command_line = process_dir.joinpath("cmdline").read_bytes()
            except OSError:
                continue
            candidates.append((int(process_dir.name), command_line))
    else:
        result = subprocess.run(
            ["ps", "-axo", "pid=,command="],
            capture_output=True,
            check=False,
            text=True,
        )
        if result.returncode != 0:
            return None
        for line in result.stdout.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0].isdecimal():
                candidates.append((int(parts[0]), parts[1]))

    matches = [
        (pid, command_line)
        for pid, command_line in candidates
        if _command_line_uses_profile(command_line, profile_directory)
    ]
    main_processes = [
        pid for pid, command_line in matches if "--type=" not in command_line
    ]
    if main_processes:
        return main_processes[0]
    return matches[0][0] if matches else None


def _write_profile_state(profile_directory: Path, pid: int, port: int) -> None:
    state_path = _profile_state_path(profile_directory)
    if _is_link_or_junction(state_path):
        raise RuntimeError("The browser profile state path must be a regular file")
    temporary = state_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"pid": pid, "port": port, "profile": str(profile_directory)}),
        encoding="utf-8",
    )
    temporary.replace(state_path)


def _read_verified_profile_state(profile_directory: Path, port: int) -> bool:
    state_path = _profile_state_path(profile_directory)
    if _is_link_or_junction(state_path):
        return False
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        pid = int(state["pid"])
        saved_port = int(state["port"])
        saved_profile = Path(state["profile"]).resolve()
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return False
    return (
        saved_port == port
        and saved_profile == profile_directory
        and _process_uses_profile(pid, profile_directory)
        and _process_owns_loopback_port(pid, port)
    )


def endpoint_is_chrome(port: int) -> bool:
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/version",
        headers={"Accept": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=1) as response:
            version = json.load(response)
    except (OSError, urllib.error.URLError, json.JSONDecodeError):
        return False
    if not isinstance(version, dict):
        return False
    browser = version.get("Browser", "")
    return isinstance(browser, str) and (
        browser.startswith("Chrome/") or browser.startswith("Chromium/")
    )


def get_chromium_executable() -> Path:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is missing. Run this helper through the skill project's uv command "
            "with --extra render."
        ) from exc

    with sync_playwright() as playwright:
        executable = Path(playwright.chromium.executable_path)
    if not executable.is_file():
        print("Installing the Playwright Chromium browser for this user...", flush=True)
        result = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=False,
        )
        if result.returncode != 0 or not executable.is_file():
            raise RuntimeError(
                "Could not install Playwright Chromium. Install Chrome or resolve the "
                "Playwright browser download error, then retry."
            )
    return executable


def is_sign_in_page(page: object) -> bool:
    current = urlsplit(getattr(page, "url", ""))
    path_parts = {part.casefold() for part in current.path.split("/") if part}
    if path_parts & AUTH_PATH_MARKERS:
        return True
    locator = page.locator(
        "input[type='password'], input[autocomplete='one-time-code'], "
        "input[name*='otp' i], input[name*='mfa' i]"
    )
    if locator.count() > 0:
        return True
    try:
        body_text = page.locator("body").inner_text(timeout=2_000).casefold()
    except Exception:
        return False
    return any(marker in body_text for marker in AUTH_TEXT_MARKERS)


def wait_for_sign_in(
    page: object,
    target_url: str,
    timeout_seconds: int,
    blocked_downgrades: list[bool] | None = None,
) -> bool:
    if blocked_downgrades:
        raise RuntimeError("Blocked an HTTPS-to-HTTP navigation or resource downgrade")
    validate_final_url(target_url, page.url)
    target_origin = _url_origin(target_url)
    if _url_origin(page.url) == target_origin and not is_sign_in_page(page):
        return True
    if timeout_seconds <= 0:
        return False

    print(
        "Sign-in or an external redirect is active. Complete any sign-in in the "
        "visible Site Mirror browser; the agent continues when the requested site returns.",
        flush=True,
    )
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        page.wait_for_timeout(1500)
        if blocked_downgrades:
            raise RuntimeError(
                "Blocked an HTTPS-to-HTTP navigation or resource downgrade"
            )
        validate_final_url(target_url, page.url)
        if _url_origin(page.url) == target_origin and not is_sign_in_page(page):
            print("Requested site is ready; continuing capture setup.", flush=True)
            return True
    return False


def print_page_summary(page: object) -> None:
    parsed = urlsplit(page.url)
    origin = f"{parsed.scheme}://{parsed.hostname}"
    if parsed.port:
        origin += f":{parsed.port}"
    title = page.title().strip()
    headings = [
        heading.strip()
        for heading in page.locator("h1, h2, h3").all_text_contents()
        if heading.strip()
    ][:12]
    print("Visible page summary (titles/headings only; no URL or form values):")
    print(f"Origin: {origin}")
    if title:
        print(f"Title: {title[:200]}")
    for heading in headings:
        print(f"Heading: {heading[:200]}")


def prepare_target_tab(
    endpoint: str,
    url: str,
    auth_wait_seconds: int,
    show_page_summary: bool,
) -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is missing. Run this helper through the skill project's uv command "
            "with --extra render."
        ) from exc

    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(endpoint, timeout=10_000)
        routed_context = None
        request_guard = None
        try:
            contexts = browser.contexts
            if not contexts:
                raise RuntimeError(
                    "The dedicated Chrome session has no browser context"
                )
            target_origin = _url_origin(url)
            matching_pages = [
                page
                for context in contexts
                for page in context.pages
                if _url_origin(page.url) == target_origin
            ]
            if len(matching_pages) > 1:
                raise RuntimeError(
                    "More than one tab is already open on the target origin; "
                    "the agent will not close or choose between them."
                )
            if matching_pages:
                page = matching_pages[0]
                context = page.context
            else:
                context = contexts[0]
                blank_pages = [
                    page for page in context.pages if page.url == "about:blank"
                ]
                page = blank_pages[0] if blank_pages else context.new_page()
            blocked_downgrades: list[bool] = []

            def guard_https_requests(route: object) -> None:
                request_url = urlsplit(route.request.url)
                if urlsplit(url).scheme == "https" and request_url.scheme == "http":
                    blocked_downgrades.append(True)
                    route.abort()
                else:
                    route.continue_()

            routed_context = context
            request_guard = guard_https_requests
            context.route("**/*", request_guard)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            except Exception as exc:
                if blocked_downgrades:
                    raise RuntimeError(
                        "Blocked an HTTPS-to-HTTP navigation or resource downgrade"
                    ) from exc
                raise RuntimeError(
                    f"Could not load the target page ({type(exc).__name__})"
                ) from exc
            if blocked_downgrades:
                raise RuntimeError(
                    "Blocked an HTTPS-to-HTTP navigation or resource downgrade"
                )
            page.wait_for_timeout(750)
            ready = wait_for_sign_in(page, url, auth_wait_seconds, blocked_downgrades)
            if blocked_downgrades:
                raise RuntimeError(
                    "Blocked an HTTPS-to-HTTP navigation or resource downgrade"
                )
            if ready and show_page_summary:
                print_page_summary(page)
            return ready
        finally:
            try:
                if routed_context and request_guard:
                    routed_context.unroute("**/*", request_guard)
            finally:
                browser.close()


def _url_origin(url: str) -> tuple[str, str, int | None] | None:
    parsed = urlsplit(url)
    if not parsed.scheme or not parsed.hostname:
        return None
    default_port = 443 if parsed.scheme == "https" else 80
    return (
        parsed.scheme.casefold(),
        parsed.hostname.casefold(),
        parsed.port or default_port,
    )


def start_or_reuse_browser(
    profile_directory: Path, url: str, remote_debugging_port: int = 0
) -> tuple[int, subprocess.Popen[bytes] | None]:
    if not 0 <= remote_debugging_port <= 65535:
        raise ValueError("--remote-debugging-port must be between 0 and 65535")
    profile_directory = validate_profile_directory(profile_directory)
    profile_directory.mkdir(parents=True, exist_ok=True)
    if _has_reparse_component(profile_directory):
        raise RuntimeError(
            "The dedicated browser profile must not use links or junctions"
        )
    _restrict_profile_permissions(profile_directory)

    active_port = read_active_port(profile_directory)
    if active_port and endpoint_is_chrome(active_port):
        if remote_debugging_port and active_port != remote_debugging_port:
            raise RuntimeError(
                "The dedicated profile is already running on a different debugging port; "
                "close it or use its current port."
            )
        if _read_verified_profile_state(profile_directory, active_port):
            return active_port, None
        browser_pid = find_profile_process(profile_directory)
        if browser_pid is not None and _process_owns_loopback_port(
            browser_pid, active_port
        ):
            _write_profile_state(profile_directory, browser_pid, active_port)
            return active_port, None
        raise RuntimeError(
            "A Chrome debugging endpoint exists, but its process cannot be verified "
            "against the dedicated profile. Refusing to attach."
        )

    if remote_debugging_port and endpoint_is_chrome(remote_debugging_port):
        browser_pid = find_profile_process(profile_directory)
        if browser_pid is not None and _process_owns_loopback_port(
            browser_pid, remote_debugging_port
        ):
            _write_profile_state(
                profile_directory, browser_pid, remote_debugging_port
            )
            return remote_debugging_port, None
        raise RuntimeError(
            "The requested debugging port is already serving Chrome, but its process "
            "cannot be verified against the dedicated profile. Refusing to attach."
        )

    if find_profile_process(profile_directory) is not None:
        raise RuntimeError(
            "Chrome is already using this profile without a verifiable debugging "
            "endpoint. Close that browser before starting capture."
        )

    executable = find_chrome()
    if executable is None:
        executable = get_chromium_executable()

    arguments = [
        str(executable),
        "--remote-debugging-address=127.0.0.1",
        f"--remote-debugging-port={remote_debugging_port}",
        f"--user-data-dir={profile_directory}",
        "--no-first-run",
        "--no-default-browser-check",
        "about:blank",
    ]
    process = subprocess.Popen(
        arguments,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        active_port = read_active_port(profile_directory)
        if (
            active_port is None
            and remote_debugging_port
            and endpoint_is_chrome(remote_debugging_port)
        ):
            active_port = remote_debugging_port
        if active_port and endpoint_is_chrome(active_port):
            if remote_debugging_port and active_port != remote_debugging_port:
                raise RuntimeError(
                    "Chrome opened its debugging endpoint on an unexpected port"
                )
            browser_pid = find_profile_process(profile_directory)
            if browser_pid is None and _process_uses_profile(
                process.pid, profile_directory
            ):
                browser_pid = process.pid
            if browser_pid is None or not _process_owns_loopback_port(
                browser_pid, active_port
            ):
                raise RuntimeError(
                    "Chrome opened CDP, but its process could not be verified against "
                    "the dedicated profile. Refusing to attach."
                )
            _write_profile_state(profile_directory, browser_pid, active_port)
            return active_port, process
        if process.poll() is not None:
            raise RuntimeError(
                "Chrome exited before opening its loopback debugging endpoint. "
                "If this dedicated profile is already open, close that window and retry."
            )
        time.sleep(0.25)
    raise RuntimeError(
        "Chrome did not start its loopback debugging endpoint. Check the browser install "
        "and dedicated profile, then retry."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Start or reuse Site Mirror's dedicated visible Chrome session, navigate it to "
            "the requested site, and report its loopback CDP endpoint."
        )
    )
    parser.add_argument("--url", required=True, help="Authorized site URL to open")
    parser.add_argument(
        "--user-data-dir",
        type=Path,
        help="Absolute path for a separate dedicated Chrome profile; defaults to Site Mirror's profile.",
    )
    parser.add_argument(
        "--remote-debugging-port",
        type=int,
        default=0,
        help="Loopback CDP port to use; 0 chooses a free port (default: 0).",
    )
    parser.add_argument(
        "--auth-wait-seconds",
        type=int,
        default=600,
        help="Wait this long for user sign-in/MFA when an authentication page is detected.",
    )
    parser.add_argument(
        "--show-page-summary",
        action="store_true",
        help="Print the visible title/headings so the agent can verify the requested app and tenant.",
    )
    args = parser.parse_args(argv)

    try:
        url = validate_target_url(args.url)
        if args.auth_wait_seconds < 0:
            raise ValueError("--auth-wait-seconds must be non-negative")
        profile = args.user_data_dir or default_profile_directory()
        port, _process = start_or_reuse_browser(
            profile, url, args.remote_debugging_port
        )
        endpoint = f"http://127.0.0.1:{port}"
        authenticated = prepare_target_tab(
            endpoint,
            url,
            args.auth_wait_seconds,
            args.show_page_summary,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Could not prepare the Site Mirror browser: {exc}", file=sys.stderr)
        return 1

    print(f"CDP endpoint: {endpoint}")
    if not authenticated:
        print(
            "Sign-in was not completed before the wait timed out. The browser remains open; "
            "retry this helper after authentication."
        )
        return 2
    print("Dedicated browser is ready on the requested site.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
