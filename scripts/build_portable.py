"""Build the dependency-free C# launcher around bundled CPython and package it.

This is a build-time script for the repository, not shipped in the product.
It never downloads anything and uses only already installed project assets.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NAME = "StaticSiteArchiver"
VERSION = "0.7.0"
PRODUCT_DIR = f"{NAME}-v{VERSION}"
# Third-party packages occasionally ship their own test suites; none are
# needed at runtime, and the product must not carry tests directories.
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".pytest_cache", ".git", "tests")


def _find_csc(explicit: str | None) -> Path:
    if explicit:
        candidate = Path(explicit)
        if candidate.is_file():
            return candidate
        raise SystemExit(f"csc not found: {candidate}")
    windir = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    for relative in (
        r"Microsoft.NET\Framework64\v4.0.30319\csc.exe",
        r"Microsoft.NET\Framework\v4.0.30319\csc.exe",
    ):
        candidate = windir / relative
        if candidate.is_file():
            return candidate
    raise SystemExit("C# compiler csc.exe was not found; pass --csc")


def _write_entry(stage: Path) -> None:
    entry = (
        "import sys\n"
        "from pathlib import Path\n"
        "HERE = Path(__file__).resolve().parent\n"
        "if str(HERE) not in sys.path:\n"
        "    sys.path.insert(0, str(HERE))\n"
        "from archiver.app.entry import main\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main())\n"
    )
    (stage / "app" / "StaticSiteArchiver.pyw").write_text(entry, encoding="utf-8", newline="\n")


def build(stage: Path, csc: Path, *, python_src: Path | None = None, packages_src: Path | None = None) -> None:
    if stage.exists():
        raise SystemExit(f"staging directory already exists; choose a fresh path: {stage}")
    python_src = Path(python_src) if python_src is not None else PROJECT_ROOT.parent / "env" / "python"
    packages_src = Path(packages_src) if packages_src is not None else PROJECT_ROOT.parent / "env" / "venvs" / "static-site-archiver" / "Lib" / "site-packages"
    if not python_src.is_dir() or not packages_src.is_dir():
        raise SystemExit("portable Python environment was not found beside the project")
    stage.mkdir(parents=True)
    runtime_python = stage / "runtime" / "python"
    runtime_packages = stage / "runtime" / "venvs" / "static-site-archiver" / "Lib" / "site-packages"
    def ignore_python(directory: str, names: list[str]) -> set[str]:
        ignored = set(IGNORE(directory, names))
        if Path(directory).resolve() == (python_src / "Lib").resolve():
            ignored.add("site-packages")  # do not ship pip and its vendored test suites
        return ignored

    shutil.copytree(python_src, runtime_python, ignore=ignore_python)
    (runtime_python / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)
    shutil.copytree(packages_src, runtime_packages, ignore=IGNORE)
    pth = runtime_python / "python312._pth"
    lines = pth.read_text(encoding="utf-8").splitlines()
    if r"..\..\app" not in lines:
        lines.insert(len(lines) - 1, r"..\..\app")
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    app_dir = stage / "app"
    shutil.copytree(PROJECT_ROOT / "src" / "archiver", app_dir / "archiver", ignore=IGNORE)
    _write_entry(stage)
    shutil.copytree(PROJECT_ROOT / "extension", stage / "extension", ignore=IGNORE)
    for name in ("README.md", "使用说明.txt", "DISCLAIMER.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        source = PROJECT_ROOT / name
        if not source.is_file():
            raise SystemExit(f"missing product document: {source}")
        shutil.copy2(source, stage / name)
    (stage / "VERSION.txt").write_text(f"{NAME} {VERSION}\n", encoding="utf-8", newline="\n")
    icon = PROJECT_ROOT / "src" / "archiver" / "app" / "assets" / "app.ico"
    manifest = PROJECT_ROOT / "packaging" / "launcher.manifest"
    launcher = PROJECT_ROOT / "packaging" / "launcher.cs"
    exe = stage / f"{NAME}.exe"
    command = [
        str(csc), "/nologo", "/target:winexe", "/optimize+", "/platform:x64",
        f"/win32icon:{icon}", f"/win32manifest:{manifest}", f"/out:{exe}", str(launcher),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="mbcs", errors="replace")
    if completed.returncode != 0 or not exe.is_file():
        raise SystemExit(f"csc failed ({completed.returncode}):\n{completed.stdout}\n{completed.stderr}")
    # Build the native folder picker from source as well; no compiled helper
    # binary is committed to the source repository.
    picker_source = PROJECT_ROOT / "packaging" / "FolderPicker.cs"
    picker_exe = app_dir / "FolderPicker.exe"
    picker = [
        str(csc), "/nologo", "/target:winexe", "/optimize+", "/platform:x64",
        f"/out:{picker_exe}", str(picker_source),
    ]
    built = subprocess.run(picker, capture_output=True, text=True, encoding="mbcs", errors="replace")
    if built.returncode != 0 or not picker_exe.is_file():
        raise SystemExit(f"csc failed building FolderPicker.exe ({built.returncode}):\n{built.stdout}\n{built.stderr}")


def verify_stage(stage: Path) -> None:
    required = [
        stage / f"{NAME}.exe", stage / "README.md", stage / "使用说明.txt", stage / "DISCLAIMER.md", stage / "LICENSE",
        stage / "runtime" / "python" / "pythonw.exe", stage / "runtime" / "python" / "python312.dll",
        stage / "app" / "StaticSiteArchiver.pyw", stage / "app" / "FolderPicker.exe", stage / "extension" / "manifest.json",
    ]
    for path in required:
        if not path.is_file():
            raise SystemExit(f"product is missing required file: {path}")
    forbidden_top = {"tests", "output", ".runtime", ".git", ".pytest_cache", "src"}
    forbidden_parts = {"__pycache__", ".pytest_cache", ".git"}
    for path in stage.rglob("*"):
        relative = path.relative_to(stage)
        if relative.parts and relative.parts[0] in forbidden_top or any(part in forbidden_parts for part in relative.parts):
            raise SystemExit(f"forbidden runtime/test/cache path in product: {path}")
    for marker in ("settings.json", "pairing_token", "startup-error.log"):
        for path in stage.rglob("*"):
            if path.is_file() and path.name == marker:
                raise SystemExit(f"runtime state leaked into product: {path}")


def publish(stage: Path, deliver_root: Path, *, make_zip: bool = True) -> tuple[Path, Path | None]:
    deliver_root.mkdir(parents=True, exist_ok=True)
    target_dir = deliver_root / PRODUCT_DIR
    target_zip = deliver_root / f"{PRODUCT_DIR}-win64.zip"
    if target_dir.exists() or target_zip.exists():
        raise SystemExit("destination already exists; refusing to overwrite an existing deliverable")
    shutil.copytree(stage, target_dir)
    if make_zip:
        with zipfile.ZipFile(target_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    archive.write(path, f"{PRODUCT_DIR}/{path.relative_to(stage).as_posix()}")
        with zipfile.ZipFile(target_zip) as archive:
            if archive.testzip() is not None:
                raise SystemExit("published ZIP failed CRC verification")
            names = archive.namelist()
            if not names or any(not name.startswith(PRODUCT_DIR + "/") for name in names):
                raise SystemExit("published ZIP has an unexpected layout")
    else:
        target_zip = None
    return target_dir, target_zip


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage-dir", default=None)
    parser.add_argument("--csc", default=None)
    parser.add_argument("--deliver-root", default=None)
    parser.add_argument("--no-zip", action="store_true", help="deliver only the unpacked product directory")
    parser.add_argument("--python-source", default=None, help="optional portable Python folder (defaults to workspace env/python)")
    parser.add_argument("--packages-source", default=None, help="optional locked site-packages folder (defaults to workspace venv)")
    parser.add_argument("--from-stage", default=None, help="publish an already built and smoke-tested stage without rebuilding")
    args = parser.parse_args()
    if args.from_stage:
        stage = Path(args.from_stage).resolve()
        verify_stage(stage)
        if not args.deliver_root:
            raise SystemExit("--from-stage requires --deliver-root")
        target_dir, target_zip = publish(stage, Path(args.deliver_root).resolve(), make_zip=not args.no_zip)
        print(json.dumps({"directory": str(target_dir), "zip": str(target_zip) if target_zip else None}, ensure_ascii=False))
        return 0
    stage = Path(args.stage_dir).resolve() if args.stage_dir else (
        PROJECT_ROOT / "build" / f"stage-{secrets.token_hex(4)}" / PRODUCT_DIR
    )
    stage.parent.mkdir(parents=True, exist_ok=True)
    build(
        stage,
        _find_csc(args.csc),
        python_src=Path(args.python_source) if args.python_source else None,
        packages_src=Path(args.packages_source) if args.packages_source else None,
    )
    verify_stage(stage)
    result: dict[str, object] = {"stage": str(stage), "files": sum(1 for p in stage.rglob("*") if p.is_file())}
    if args.deliver_root:
        target_dir, target_zip = publish(stage, Path(args.deliver_root).resolve(), make_zip=not args.no_zip)
        result.update({"directory": str(target_dir), "zip": str(target_zip) if target_zip else None})
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
