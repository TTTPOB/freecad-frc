"""Install the upstream FreeCAD workbench, without starting FreeCAD."""

import json
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from .errors import LocalError

REVISION = "987dfb4b929535db18e69bd5b714b905e94e9af4"
_URL = f"https://codeload.github.com/neka-nat/freecad-mcp/zip/{REVISION}"
_ADDON = Path("addon/FreeCADMCP")


def _mod_dir() -> Path:
    if sys.platform == "win32":
        root = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    elif sys.platform == "darwin":
        root = Path.home() / "Library/Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return root / "FreeCAD/v1-1/Mod"


def _download(work: Path) -> Path:
    archive = work / "source.zip"
    with urllib.request.urlopen(_URL, timeout=60) as response, archive.open("wb") as out:
        shutil.copyfileobj(response, out)
    directory = Path(f"freecad-mcp-{REVISION}") / _ADDON
    with zipfile.ZipFile(archive) as package:
        for member in package.namelist():
            if Path(member).is_relative_to(directory):
                package.extract(member, work)
    return work / directory


def install(dest: Path | None = None, source: Path | None = None, force: bool = False,
            auto_start: bool = False) -> dict:
    mod = dest.expanduser() if dest is not None else _mod_dir()
    target = mod / "FreeCADMCP"
    settings = mod.parent / "freecad_mcp_settings.json"
    if target.exists() and not force:
        raise LocalError("addon_exists", f"{target} exists; use --force to replace it", stage="setup")
    try:
        if auto_start:
            prefs = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
            if not isinstance(prefs, dict):
                raise ValueError(f"Expected a JSON object in {settings}")
            prefs["auto_start_rpc"] = True
        mod.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=mod) as tmp:
            work = Path(tmp)
            root = source.expanduser() if source is not None else _download(work)
            if (root / _ADDON).is_dir():
                root = root / _ADDON
            required = ("InitGui.py", "package.xml", "rpc_server/rpc_server.py")
            if not all((root / name).is_file() for name in required):
                raise LocalError("invalid_addon", f"No FreeCADMCP addon in {root}", stage="setup")
            staged = work / "new"
            shutil.copytree(root, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            if target.exists():
                target.rename(work / "old")
            staged.rename(target)
            if auto_start:
                updated = work / "settings.json"
                updated.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
                updated.replace(settings)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise LocalError("addon_install_failed", f"Cannot install {target}: {exc}", stage="setup") from exc
    return {"path": str(target), "source": str(source) if source else _URL,
            "revision": None if source else REVISION, "auto_start_enabled": auto_start}