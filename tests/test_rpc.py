import contextlib
import io
import sys
import threading
from types import SimpleNamespace
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

import pytest

from frc import freecad
from frc.config import Instance
from frc.errors import FreeCADError, ReplyError, ReplyTimeout
from frc.transport import call


@pytest.fixture
def rpc(monkeypatch):
    monkeypatch.delenv("FRC_TOKEN", raising=False)

    class Handler(SimpleXMLRPCRequestHandler):
        def do_POST(self):
            server.requests.append(self.headers.get("Authorization"))
            if server.drop:
                self.rfile.read(int(self.headers["Content-Length"]))
                return
            super().do_POST()

    with SimpleXMLRPCServer(("127.0.0.1", 0), Handler, logRequests=False) as server:
        server.requests = []
        server.drop = False
        server.instance = Instance("gui", *server.server_address, None)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def test_lost_post_never_replayed(rpc, monkeypatch):
    rpc.drop = True
    monkeypatch.setenv("FRC_TOKEN", "test")
    with pytest.raises(ReplyError):
        call(rpc.instance, 2, "execute_code", "pass")
    assert rpc.requests == ["Bearer test"]


def gui(script, timeout, rollback, *, window=None):
    if window is None:
        window = SimpleNamespace(isActiveWindow=lambda: True)
    api = SimpleNamespace(getMainWindow=lambda: window)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        try:
            exec(script, {"App": "app", "Gui": api})
        except Exception as exc:
            return {"success": False, "error": str(exc), "output": buffer.getvalue(),
                    "mutation_outcome": "rolled_back" if rollback else "partial_or_unknown"}
        return {"success": True, "message": "Output: " + buffer.getvalue()}


def test_script_streams_and_result(rpc):
    rpc.register_function(gui, "execute_code")
    reply = freecad.execute(rpc.instance, 2, """
import sys
print('零件 <&>')
print('FRC:', file=sys.stderr)
result[App] = [Gui is FreeCADGui, 2**40]
""")
    assert reply == {"result": {"app": [True, 2**40]}, "stdout": "零件 <&>\n", "stderr": "FRC:\n"}
    assert rpc.requests == [None]


@pytest.mark.parametrize("active, initial, during", [(False, 2, 3), (True, 2, 2), (False, 3, 3)])
def test_windows_focus_during_script(monkeypatch, active, initial, during):
    monkeypatch.setattr(sys, "platform", "win32")
    qt = SimpleNamespace(WindowDoesNotAcceptFocus=1)
    monkeypatch.setitem(sys.modules, "PySide", SimpleNamespace(QtCore=SimpleNamespace(Qt=qt)))

    class Window:
        bits = initial

        def setFlag(self, flag, enabled):
            self.bits = self.bits | flag if enabled else self.bits & ~flag

        def flags(self):
            return self.bits

    handle = Window()
    window = SimpleNamespace(isActiveWindow=lambda: active, windowHandle=lambda: handle)
    source = "raise ValueError(Gui.getMainWindow().windowHandle().flags())"
    reply = gui(freecad._EXEC.replace("__FRC_SOURCE__", repr(source)), 2, False, window=window)
    assert reply["error"] == str(during)
    assert handle.flags() == initial


def test_failure_propagates_to_rollback(rpc):
    rpc.register_function(gui, "execute_code")
    with pytest.raises(FreeCADError, match="broken") as caught:
        freecad.execute(rpc.instance, 2, "print('before'); raise ValueError('broken')", rollback=True)
    assert caught.value.details["stdout"] == "before\n"
    assert "ValueError: broken" in caught.value.details["traceback"]
    assert caught.value.details["mutation_outcome"] == "rolled_back"


def test_late_task_recovery(rpc):
    state = {"task_id": "t", "state": "timed_out_running"}

    @rpc.register_function
    def execute_code(script, timeout, rollback):
        state["result"] = gui(script, timeout, rollback)
        return {"success": False, "task_id": "t", "mutation_outcome": "still_running"}

    rpc.register_function(lambda id: {"success": True, "task": state}, "get_task_status")
    with pytest.raises(ReplyTimeout) as caught:
        freecad.execute(rpc.instance, 0.2, "result['n'] = 7")
    assert caught.value.details["task_id"] == "t"
    assert len(rpc.requests) >= 2
    state["state"] = "done"
    assert freecad.job(rpc.instance, 2, "task", "t", result=True)["result"] == {"n": 7}
    state["result_truncated"] = True
    with pytest.raises(ReplyError):
        freecad.job(rpc.instance, 2, "task", "t", result=True)


def test_async_status_and_failure(rpc):
    record = {"id": "j", "state": "running", "code": "preview"}
    rpc.register_function(lambda script: {"success": True, "job_id": "j", "message": "started"},
                          "execute_code_async")
    rpc.register_function(lambda id: {"success": True, "job": record}, "get_async_status")
    submission = freecad.execute(rpc.instance, 2, "pass", asynchronous=True)
    assert submission["job_id"] == "j"
    assert freecad.job(rpc.instance, 2, "async", "j") == {"kind": "async", "job_id": "j", "state": "running"}
    record.update(state="failed", error="worker failed")
    with pytest.raises(FreeCADError, match="worker failed"):
        freecad.job(rpc.instance, 2, "async", "j", result=True)
