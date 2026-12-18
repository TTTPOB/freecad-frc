"""Execute scripts and recover results without submitting a script twice."""

import json
import time
from pathlib import Path

from .config import Instance
from .errors import ConnectError, FreeCADError, ReplyError, ReplyTimeout, UsageError
from .transport import call


_EXEC = (Path(__file__).parent / "snippets/exec.py.txt").read_text(encoding="utf-8")


def _failure(reply, **details):
    for key in ("mutation_outcome", "cleanup_errors", "task_id", "job_id", "traceback"):
        if key in reply:
            details[key] = reply[key]
    return FreeCADError("freecad_error", reply.get("error", "Execution failed"), stage="execute", **details)


def _decode(reply):
    text = reply.get("message" if reply["success"] else "output", "")
    _, marker, encoded = text.partition("FRC:")
    try:
        payload = json.loads(encoded) if marker else {}
    except ValueError as exc:
        raise ReplyError("reply_malformed", "Invalid script output.", stage="receive") from exc
    if not reply["success"]:
        payload.pop("result", None)
        raise _failure(reply, **payload)
    if not marker:
        raise ReplyError("reply_malformed", "Missing script result.", stage="receive")
    return payload


def execute(instance: Instance, timeout: float, code: str, *, asynchronous=False, rollback=False) -> dict:
    if asynchronous:
        if rollback:
            raise UsageError("async_rollback", "Rollback requires GUI execution.", stage="execute")
        reply = call(instance, timeout, "execute_code_async", "result = {}\n" + code)
        if not reply["success"]:
            raise _failure(reply)
        return {"kind": "async", "job_id": reply["job_id"], "message": reply["message"]}

    script = _EXEC.replace("__FRC_SOURCE__", repr(code))
    deadline = time.monotonic() + timeout
    # Leave room to receive the task ID before the socket times out. Late
    # results over 64 KiB are truncated, so prefer a direct reply when possible.
    reply = call(instance, timeout, "execute_code", script, timeout - min(1, timeout / 4), rollback)
    if reply.get("mutation_outcome") != "still_running" or not reply.get("task_id"):
        return _decode(reply)
    task_id = reply["task_id"]
    try:
        while (remaining := deadline - time.monotonic()) > 0:
            task = _status(instance, remaining, "task", task_id)
            if task["state"] in ("done", "failed", "cancelled"):
                return _result("task", task)
            time.sleep(max(0, min(0.1, deadline - time.monotonic())))
    except ConnectError as exc:
        raise ReplyError("poll_failed", f"Lost contact while polling task {task_id}.",
                         stage="job", kind="task", task_id=task_id) from exc
    except (ReplyTimeout, ReplyError, FreeCADError) as exc:
        exc.details.update(kind="task", task_id=task_id)
        raise
    raise ReplyTimeout(
        "task_timeout", f"Check frc job result {task_id} --kind task before retrying.",
        stage="execute", kind="task", task_id=task_id,
    )


def _status(instance, timeout, kind, id):
    reply = call(instance, timeout, f"get_{kind}_status", id)
    if not reply["success"]:
        raise _failure(reply, kind=kind)
    if kind == "task":
        return reply["task"]
    record = reply["job"]
    record.pop("code", None)  # Script preview, not an error code.
    record["job_id"] = record.pop("id")
    return record


def _result(kind, record):
    if record.get("result_truncated"):
        raise ReplyError("result_truncated", "The add-on truncated the stored GUI result.",
                         stage="job", task_id=record["task_id"])
    if kind == "task" and isinstance(record.get("result"), dict):
        return _decode(record["result"])
    if record["state"] in ("failed", "cancelled"):
        raise _failure(record, kind=kind)
    if record["state"] != "done":
        raise FreeCADError("job_pending", "Job has not finished.", stage="job", kind=kind, state=record["state"])
    return {"kind": kind, **record}


def job(instance: Instance, timeout: float, kind: str, id: str, *, result=False) -> dict:
    record = _status(instance, timeout, kind, id)
    if result:
        return _result(kind, record)
    record.pop("result", None)
    return {"kind": kind, **record}
