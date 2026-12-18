import io
import json

import pytest

from frc import cli


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("FRC_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("FRC_STATE_DIR", str(tmp_path))
    monkeypatch.delenv("FRC_INSTANCE", raising=False)


def test_exec_sources_and_routing(tmp_path, monkeypatch, capsys):
    def execute(instance, timeout, code, **options):
        return dict(script=code, rollback=options["rollback"])

    monkeypatch.setattr(cli.freecad, "execute", execute)
    script = tmp_path / "part.py"
    script.write_text("孔", encoding="utf-8-sig")
    monkeypatch.setattr("sys.stdin", io.StringIO("孔"))
    for source in ([str(script)], ["-c", "孔"], ["-"]):
        assert cli.main(["exec", "--rollback", *source]) == 0
        out = json.loads(capsys.readouterr().out)
        assert out["script"] == "孔" and out["rollback"] and out["instance"] == "local"


def test_invalid_input_uses_stderr(capsys):
    assert cli.main(["exec", "--timeout", "nan", "-c", "pass"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and json.loads(captured.err)["stage"] == "arguments"


def test_denied_state_prevents_spawn(tmp_path, monkeypatch, capsys):
    (tmp_path / "config.toml").write_text('[instances.gui]\nhost="127.0.0.1"\nport=9875\nlaunch=["FreeCAD"]')
    monkeypatch.setenv("DSH_SQLITE_BROKER", str(tmp_path / "missing.sock"))
    monkeypatch.setattr(cli.launch, "_listening", lambda *args: False)
    monkeypatch.setattr(cli.launch.subprocess, "Popen", lambda *a, **kw: pytest.fail("spawned"))
    assert cli.main(["start", "gui"]) == 5
    assert json.loads(capsys.readouterr().err)["code"] == "state_broker_failed"