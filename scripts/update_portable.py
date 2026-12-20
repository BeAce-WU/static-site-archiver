"""Transactional portable-directory update.

Only the target application directory is modified. User data (data/) and user
archives (output/) inside that directory are protected. Old product files are
moved to an in-directory backup; the new product is staged, verified, moved in,
and the backup is restored automatically if anything fails.

Usage:
  python scripts/update_portable.py --source <clean stage dir> --target <portable dir> --log <log file>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path


REQUIRED = (
    "StaticSiteArchiver.exe",
    "VERSION.txt",
    "README.md",
    "使用说明.txt",
    "DISCLAIMER.md",
    "LICENSE",
    "app/StaticSiteArchiver.pyw",
    "app/archiver/app/entry.py",
    "runtime/python/pythonw.exe",
    "runtime/python/python312.dll",
    "extension/manifest.json",
)
FORBIDDEN_TOP = {"data", "output", "tests", "src", ".runtime", ".update-staging", ".update-backup"}
FORBIDDEN_PARTS = {"__pycache__", ".pytest_cache", ".git", "tests"}
FORBIDDEN_MARKERS = {"settings.json", "pairing_token", "startup-error.log", "archiver.log", "tasks.json"}
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".tmp", ".part", ".log"}
TARGET_NAME_RE = re.compile(r"^StaticSiteArchiver-v\d+\.\d+\.\d+(?:-Test)?$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_source(source: Path) -> list[str]:
    if not source.is_dir():
        raise SystemExit(f"source stage does not exist: {source}")
    missing = [name for name in REQUIRED if not (source / name).is_file()]
    if missing:
        raise SystemExit("source stage is incomplete: " + ", ".join(missing))
    problems: list[str] = []
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        if relative.parts and relative.parts[0] in FORBIDDEN_TOP:
            problems.append(str(relative))
        elif any(part in FORBIDDEN_PARTS for part in relative.parts):
            problems.append(str(relative))
        elif path.name in FORBIDDEN_MARKERS:
            problems.append(str(relative))
        elif path.is_file() and path.suffix.lower() in FORBIDDEN_SUFFIXES:
            problems.append(str(relative))
        elif path.is_file() and path.name.lower().endswith((".tmp", ".part", ".bak")):
            problems.append(str(relative))
    if problems:
        raise SystemExit("source stage contains forbidden runtime/test/cache/state files: " + ", ".join(problems[:10]))
    return sorted(str(path.relative_to(source)) for path in source.rglob("*") if path.is_file())


def _copy_product(source: Path, staging: Path, files: list[str]) -> dict[str, str]:
    staging.mkdir(parents=True)
    manifest: dict[str, str] = {}
    for relative in files:
        src = source / relative
        dst = staging / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        manifest[relative] = _sha256(dst)
    # Verify staged copies against source before touching the live directory.
    for relative, expected in manifest.items():
        if _sha256(staging / relative) != expected or _sha256(source / relative) != expected:
            raise SystemExit(f"staged file verification failed: {relative}")
    return manifest


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def update(source: Path, target: Path, log_path: Path) -> int:
    source = source.resolve()
    target = target.resolve()
    if not TARGET_NAME_RE.fullmatch(target.name):
        raise SystemExit(f"refusing to update a non-portable target name: {target}")
    log_lines: list[str] = []

    def log(message: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
        log_lines.append(line)
        print(line, flush=True)

    files = _validate_source(source)
    token = secrets_token = os.urandom(4).hex()
    log(f"update source={source} target={target} product_files={len(files)}")
    target.mkdir(parents=True, exist_ok=True)
    staging = target / f".update-staging-{token}"
    backup = target / f".update-backup-{token}"
    moved_in: list[Path] = []
    backed_up: list[Path] = []
    try:
        manifest = _copy_product(source, staging, files)
        log(f"staged {len(manifest)} files at {staging}; hash verification passed")
        protected = {"data", "output", staging.name, backup.name}
        old_entries = [entry for entry in target.iterdir() if entry.name not in protected]
        # Old top-level logs/temp/partial residue are listed and removed without backup.
        junk_names = {"tmp", "temp", ".tmp", ".cache", "cache", "build", "dist", "__pycache__", ".pytest_cache"}
        junk = [entry for entry in old_entries if entry.name.lower() in junk_names or entry.name.lower().endswith((".tmp", ".part", ".log", ".bak", ".old"))]
        product_old = [entry for entry in old_entries if entry not in junk]
        log("old product entries to replace (moved to in-app backup): " + (", ".join(e.name for e in product_old) if product_old else "(none)"))
        log("old residue entries to delete: " + (", ".join(e.name for e in junk) if junk else "(none)"))
        backup.mkdir(parents=True)
        for entry in product_old:
            destination = backup / entry.name
            shutil.move(str(entry), str(destination))
            backed_up.append(entry)
        for entry in junk:
            _remove(entry)
        for entry in sorted(staging.iterdir(), key=lambda p: p.name.lower()):
            destination = target / entry.name
            shutil.move(str(entry), str(destination))
            moved_in.append(destination)
        # Post-move verification.
        missing = [name for name in REQUIRED if not (target / name).is_file()]
        if missing:
            raise RuntimeError("updated product is missing required files: " + ", ".join(missing))
        for relative, expected in manifest.items():
            if not (target / relative).is_file() or _sha256(target / relative) != expected:
                raise RuntimeError(f"post-update verification failed: {relative}")
        log(f"post-update verification passed for {len(manifest)} product files; protected data/output untouched")
        shutil.rmtree(backup)
        shutil.rmtree(staging, ignore_errors=True)
        (target / "UPDATE_INFO.txt").write_text(
            f"updated_at={time.strftime('%Y-%m-%d %H:%M:%S')}\nsource={source}\nfiles={len(manifest)}\n",
            encoding="utf-8",
            newline="\n",
        )
        (target / "UPDATE_INFO.txt").unlink(missing_ok=True)
        return_code = 0
    except BaseException as exc:
        log(f"update failed: {type(exc).__name__}: {exc}; rolling back")
        for entry in moved_in:
            try:
                _remove(entry)
            except OSError as rollback_exc:
                log(f"rollback remove failed for {entry}: {rollback_exc}")
        for entry in backed_up:
            source_backup = backup / entry.name
            if source_backup.exists():
                try:
                    shutil.move(str(source_backup), str(entry))
                except OSError as rollback_exc:
                    log(f"rollback restore failed for {entry}: {rollback_exc}")
        try:
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(backup, ignore_errors=True)
        except OSError:
            pass
        log("rollback complete; previous product retained if it existed")
        return_code = 1
    finally:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(log_lines) + "\n")
    return return_code


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--log", required=True)
    args = parser.parse_args()
    return update(Path(args.source), Path(args.target), Path(args.log))


if __name__ == "__main__":
    raise SystemExit(main())
