import io
import json
import zipfile

import pytest

from frc import addon
from frc.errors import LocalError


def test_local_install_and_replace(tmp_path):
    source = tmp_path / "checkout/addon/FreeCADMCP"
    (source / "rpc_server").mkdir(parents=True)
    for name in ("InitGui.py", "package.xml", "rpc_server/rpc_server.py"):
        (source / name).write_text("original")
    prefs = tmp_path / "freecad_mcp_settings.json"
    prefs.write_text('{"restricted_mode":true}')
    mod = tmp_path / "Mod"
    addon.install(mod, tmp_path / "checkout", auto_start=True)
    assert json.loads(prefs.read_text()) == {"auto_start_rpc": True, "restricted_mode": True}
    installed = mod / "FreeCADMCP/rpc_server/rpc_server.py"
    assert installed.read_text() == "original"
    (source / "rpc_server/rpc_server.py").write_text("new")
    with pytest.raises(LocalError, match="--force"):
        addon.install(mod, source)
    with pytest.raises(LocalError, match="No FreeCADMCP"):
        addon.install(mod, tmp_path / "bad", force=True)
    assert installed.read_text() == "original"
    addon.install(mod, source, force=True)
    assert installed.read_text() == "new"


def test_download_install(tmp_path, monkeypatch):
    def download(url, timeout):
        buf = io.BytesIO()
        revision = url.rsplit("/", 1)[1]
        with zipfile.ZipFile(buf, "w") as archive:
            for path in ("InitGui.py", "package.xml", "rpc_server/rpc_server.py"):
                archive.writestr(f"freecad-mcp-{revision}/addon/FreeCADMCP/{path}", "downloaded")
        return io.BytesIO(buf.getvalue())

    monkeypatch.setattr(addon.urllib.request, "urlopen", download)
    monkeypatch.setattr(addon.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    addon.install()
    data = tmp_path / "FreeCAD/v1-1"
    assert (data / "Mod/FreeCADMCP/InitGui.py").read_text() == "downloaded"
    assert not (data / "freecad_mcp_settings.json").exists()