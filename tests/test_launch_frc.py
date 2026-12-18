import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from frc import launch, state
from frc.config import Instance
from frc.errors import ConfigError, ReplyTimeout


@pytest.fixture
def gui(tmp_path, monkeypatch):
    monkeypatch.setenv("FRC_STATE_DIR", str(tmp_path))
    return Instance("gui", "127.0.0.1", 19875, ("FreeCAD", "--user-cfg", "user.cfg"))


def test_managed_launch_and_stop(gui, monkeypatch):
    events = []
    app = SimpleNamespace()
    rpc = SimpleNamespace(rpc_server_instance=SimpleNamespace(server_address=("127.0.0.1", 9875)),
                          stop_rpc_server=lambda: events.append("stop"), start_rpc_server=events.append)
    timer = SimpleNamespace(singleShot=lambda delay, callback: callback())
    window = SimpleNamespace(close=lambda: events.append("close"))
    monkeypatch.setitem(sys.modules, "FreeCAD", app)
    monkeypatch.setitem(sys.modules, "rpc_server", SimpleNamespace(rpc_server=rpc))
    monkeypatch.setitem(sys.modules, "PySide", SimpleNamespace(QtCore=SimpleNamespace(QTimer=timer)))

    def spawn(argv, **kwargs):
        assert argv[:-1] == list(gui.launch)
        exec(Path(argv[-1]).read_text(), {})
        return SimpleNamespace(pid=123, poll=lambda: None)

    def execute(instance, timeout, code):
        namespace = dict(App=app, Gui=SimpleNamespace(getMainWindow=lambda: window))
        exec(code, namespace)
        return {"result": namespace["result"]}

    monkeypatch.setattr(launch.subprocess, "Popen", spawn)
    monkeypatch.setattr(launch.freecad, "execute", execute)
    monkeypatch.setattr(launch, "_listening", lambda *args: False)
    assert launch.start(gui, 1)["pid"] == os.getpid()
    assert events == ["stop", gui.port]
    assert state.get_started(gui.name).pid == os.getpid()
    state.record_started(gui.name, os.getpid() + 1, gui.launch, gui.host, gui.port)
    with pytest.raises(ConfigError, match="not the recorded"):
        launch.stop(gui, 1)
    assert "close" not in events
    state.record_started(gui.name, os.getpid(), gui.launch, gui.host, gui.port)
    assert launch.stop(gui, 1)["stopped"]
    assert events[-1] == "close"
    assert state.get_started(gui.name) is None


def test_windows_macro_path_from_wsl(gui, tmp_path, monkeypatch):
    instance = Instance(gui.name, gui.host, gui.port, ("/mnt/c/FreeCAD.exe",))
    windows_path = r"C:\Temp\launch\start.FCMacro"

    def output(argv, **kwargs):
        command, *args = argv
        if command == "cmd.exe":
            assert "/u" in args
            return "C:\\临时目录\r\n".encode("utf-16le")
        if args[0] == "-u":
            assert args[1] == r"C:\临时目录"
            return str(tmp_path).encode()
        assert Path(args[1]).is_relative_to(tmp_path)
        assert Path(args[1]).is_file()
        return windows_path.encode()

    def spawn(argv, **kwargs):
        assert argv == [*instance.launch, windows_path]
        return SimpleNamespace(pid=321)

    monkeypatch.setattr(launch.sys, "platform", "linux")
    monkeypatch.setattr(launch.subprocess, "check_output", output)
    monkeypatch.setattr(launch, "_listening", lambda *args: False)
    monkeypatch.setattr(launch, "_wait_ready", lambda *args: 987)
    monkeypatch.setattr(launch.subprocess, "Popen", spawn)
    assert launch.start(instance)["pid"] == 987


def test_manual_server_is_not_managed(gui, monkeypatch):
    monkeypatch.setattr(launch, "_listening", lambda *args: True)
    with pytest.raises(ConfigError, match="already in use"):
        launch.start(gui)
    with pytest.raises(ConfigError, match="not started"):
        launch.stop(gui)


def test_stop_timeout_does_not_resubmit_or_forget(gui, monkeypatch):
    state.record_started(gui.name, 456, gui.launch, gui.host, gui.port)
    requests = []

    def unresponsive(*args):
        requests.append(args)
        raise ReplyTimeout("timeout", "No reply", stage="receive")

    monkeypatch.setattr(launch.freecad, "execute", unresponsive)
    with pytest.raises(ReplyTimeout):
        launch.stop(gui, 1)
    assert len(requests) == 1
    assert state.get_started(gui.name).pid == 456