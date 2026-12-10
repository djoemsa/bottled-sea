from __future__ import annotations

import subprocess
import sys
from pathlib import Path

IGNORE_PROBES = {
    "/web_scraper.log": Path("web_scraper.log"),
    "/mirrors/": Path("mirrors") / ".site-mirror-ignore-check",
    "/.site-mirror-captures/": Path(".site-mirror-captures")
    / ".site-mirror-ignore-check",
}


def git_repository_root(start: Path | None = None) -> Path:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start or Path.cwd(),
            capture_output=True,
            check=False,
            text=True,
        )
    except OSError as exc:
        raise RuntimeError("Git is required to prepare capture output ignores") from exc
    if result.returncode != 0:
        raise RuntimeError("Run Site Mirror from inside the target Git checkout")
    return Path(result.stdout.strip()).resolve()


def _is_link_or_junction(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", lambda: False)
    return path.is_symlink() or is_junction()


def _is_ignored(repository_root: Path, relative_path: Path) -> bool:
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(repository_root),
                "check-ignore",
                "--quiet",
                str(relative_path).replace("\\", "/"),
            ],
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError("Could not verify Site Mirror output ignore rules") from exc
    if result.returncode not in {0, 1}:
        raise RuntimeError("Git could not verify the target checkout's ignore rules")
    return result.returncode == 0


def ensure_target_ignores(start: Path | None = None) -> Path:
    repository_root = git_repository_root(start)
    ignore_file = repository_root / ".gitignore"
    if _is_link_or_junction(ignore_file):
        raise RuntimeError(
            "Refusing to edit a symbolic link used as the target .gitignore"
        )

    missing_patterns = [
        pattern
        for pattern, probe in IGNORE_PROBES.items()
        if not _is_ignored(repository_root, probe)
    ]
    if missing_patterns:
        try:
            current = ignore_file.read_bytes() if ignore_file.is_file() else b""
            additions = b"\n# Site Mirror local capture outputs\n"
            additions += "".join(f"{pattern}\n" for pattern in missing_patterns).encode(
                "utf-8"
            )
            separator = (
                b"\n" if current and not current.endswith((b"\n", b"\r")) else b""
            )
            with ignore_file.open("ab") as output:
                output.write(separator + additions)
        except OSError as exc:
            raise RuntimeError(
                "Could not add Site Mirror output rules to target .gitignore"
            ) from exc

        unignored = [
            probe
            for pattern, probe in IGNORE_PROBES.items()
            if not _is_ignored(repository_root, probe)
        ]
        if unignored:
            raise RuntimeError(
                "Target .gitignore still does not ignore all Site Mirror output paths"
            )
        print("Added missing Site Mirror output rules to the target .gitignore.")
    else:
        print("Target Git checkout already ignores Site Mirror output paths.")
    return repository_root


def main() -> int:
    try:
        ensure_target_ignores()
    except RuntimeError as exc:
        print(f"Could not prepare the target checkout: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
