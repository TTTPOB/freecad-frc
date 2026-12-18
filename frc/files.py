"""Move files between the client and the FreeCAD GUI over RPC."""

import base64
from importlib.resources import files
from pathlib import Path

from .config import Instance
from .errors import LocalError
from .freecad import execute


def _run(instance: Instance, timeout: float, operation: str, **params) -> dict:
    snippet = files("frc").joinpath("snippets", "files", f"{operation}.py.txt")
    code = f"params = {params!r}\n" + snippet.read_text(encoding="utf-8")
    return execute(instance, timeout, code)["result"]


def _save(output: Path, data: bytes) -> dict:
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    except OSError as exc:
        raise LocalError("write_failed", str(exc), stage="write", path=str(output)) from exc
    return {"path": str(output.absolute()), "bytes": len(data)}


def screenshot(instance: Instance, timeout: float, output: Path) -> dict:
    result = _run(instance, timeout, "screenshot")
    return _save(output, base64.b64decode(result["data"]))


def upload(instance: Instance, timeout: float, source: Path, remote: str) -> dict:
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise LocalError("read_failed", str(exc), stage="read", path=str(source)) from exc
    result = _run(instance, timeout, "upload", remote=remote, data=base64.b64encode(data).decode("ascii"))
    return {"path": str(source.absolute()), "remote": remote, "bytes": result["bytes"]}


def download(instance: Instance, timeout: float, remote: str, output: Path) -> dict:
    result = _run(instance, timeout, "download", remote=remote)
    return {**_save(output, base64.b64decode(result["data"])), "remote": remote}


def export(instance: Instance, timeout: float, fmt: str, output: Path, doc: str | None = None) -> dict:
    result = _run(instance, timeout, "export", fmt=fmt, doc=doc)
    saved = _save(output, base64.b64decode(result["data"]))
    return {**saved, "format": fmt, "document": result["document"]}
