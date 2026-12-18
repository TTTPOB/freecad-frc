"""Launch FreeCAD with an RPC startup macro; close only recorded processes."""

import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from . import freecad, state
from .config import Instance
from .errors import ConfigError, ConnectError, LocalError, ReplyError, ReplyTimeout


def _snippet(name: str, **fields) -> str:
    path = Path(__file__).parent / "snippets" / "launch" / f"{name}.py.txt"
    return path.read_text(encoding="utf-8").format(**fields)


def _listening(instance: Instance, timeout: float, stage: str) -> bool:
    try:
        with socket.create_connection((instance.host, instance.port), timeout=min(timeout, 0.25)):
            return True
    except (ConnectionRefusedError, TimeoutError):
        return False
    except OSError as exc:
        raise LocalError("port_probe_failed", str(exc), stage=stage) from exc


def _output(*args: str) -> str:
    data = subprocess.check_output(args, stderr=subprocess.DEVNULL)
    return data.decode("utf-16le" if args[0] == "cmd.exe" else "utf-8").strip()


def start(instance: Instance, timeout: float = 60) -> dict:
    argv = instance.launch
    if not argv:
        raise ConfigError("no_launch", f"No launch command for {instance.name!r}", stage="start")
    if _listening(instance, timeout, "start"):
        raise ConfigError("port_in_use", f"{instance.host}:{instance.port} already in use; check "
                          "FreeCAD MCP auto-start or a manually started server", stage="start")
    state.prepare_launch()
    token = uuid.uuid4().hex
    wsl = sys.platform == "linux" and argv[0].lower().endswith(".exe")
    detach = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
              if sys.platform == "win32" else {"start_new_session": True})
    try:
        temp = _output("wslpath", "-u", _output("cmd.exe", "/d", "/u", "/c", "echo %TEMP%")) if wsl else None
        with tempfile.TemporaryDirectory(dir=temp) as directory:
            macro = Path(directory) / "start.FCMacro"
            macro.write_text(_snippet("start", token=token, port=instance.port), encoding="utf-8")
            path = _output("wslpath", "-w", str(macro)) if wsl else str(macro)
            process = subprocess.Popen([*argv, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, **detach)
            pid = _wait_ready(instance, process, token, timeout)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise LocalError("launch_failed", f"Cannot launch {instance.name}: {exc}", stage="start") from exc
    state.record_started(instance.name, pid, argv, instance.host, instance.port, state.current_session())
    return {"name": instance.name, "pid": pid, "port": instance.port}


def _wait_ready(instance: Instance, process: subprocess.Popen, token: str, timeout: float) -> int:
    deadline = time.monotonic() + timeout
    code = _snippet("identify")
    while (remaining := deadline - time.monotonic()) > 0:
        if (status := process.poll()) is not None:
            raise LocalError("launch_exited", f"Launch command exited with status {status}",
                             stage="start", pid=process.pid)
        try:
            info = freecad.execute(instance, min(remaining, 2), code)["result"]
        except (ConnectError, ReplyError, ReplyTimeout):
            pass  # Only this read-only readiness probe is retried.
        else:
            if info["token"] == token:
                return info["pid"]
        time.sleep(min(remaining, 0.1))
    raise LocalError("launch_timeout", f"No matching FreeCAD RPC server on port {instance.port}; "
                     "check the addon installation and auto-start settings. Process was not stopped.",
                     stage="start", pid=process.pid)


def stop(instance: Instance, timeout: float = 10) -> dict:
    record = state.get_started(instance.name)
    if not record:
        raise ConfigError("not_started_by_frc", f"{instance.name!r} was not started by frc", stage="stop")
    if (record.host, record.port) != (instance.host, instance.port):
        raise ConfigError("endpoint_changed", "Configured host or port changed since start", stage="stop")
    deadline = time.monotonic() + timeout
    try:
        reply = freecad.execute(instance, timeout, _snippet("stop", pid=record.pid))["result"]
    except ConnectError as exc:
        if not isinstance(exc.__cause__, ConnectionRefusedError):
            raise
        state.clear_started(instance.name)
        return {"name": instance.name, "pid": record.pid, "stopped": True, "already_stopped": True}
    if not reply["managed"] or reply["pid"] != record.pid:
        raise ConfigError("pid_mismatch", "The RPC server is not the recorded FreeCAD process", stage="stop")
    while (remaining := deadline - time.monotonic()) > 0:
        if not _listening(instance, remaining, "stop"):
            state.clear_started(instance.name)
            return {"name": instance.name, "pid": record.pid, "stopped": True}
        time.sleep(min(remaining, 0.1))
    raise LocalError("still_listening", "FreeCAD is still listening; check for a save dialog",
                     stage="stop", pid=record.pid)