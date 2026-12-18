import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from frc import files
from frc.config import Instance
from frc.errors import LocalError


GUI = Instance("gui", "127.0.0.1", 9875, None)


@pytest.fixture
def gui(monkeypatch):
    api = SimpleNamespace(App=SimpleNamespace(), Gui=SimpleNamespace())

    def execute(instance, timeout, code):
        namespace = {**vars(api), "result": {}}
        exec(code, namespace)
        return {"result": namespace["result"]}

    monkeypatch.setattr(files, "execute", execute)
    return api


def test_transfer_binary_files(gui, tmp_path):
    source = tmp_path / "in"
    remote = tmp_path / "GUI's folder" / "零件.FCStd"
    output = tmp_path / "client" / "out"
    source.write_bytes(bytes(range(256)))
    uploaded = files.upload(GUI, 10, source, str(remote))
    assert remote.read_bytes() == source.read_bytes()
    assert uploaded["bytes"] == 256
    remote.write_bytes(b"\x00new\xff")
    downloaded = files.download(GUI, 10, str(remote), output)
    assert output.read_bytes() == remote.read_bytes()
    assert downloaded["bytes"] == 5


def test_missing_upload_source(tmp_path):
    with pytest.raises(LocalError):
        files.upload(GUI, 10, tmp_path / "missing", "example.FCStd")


def test_current_view_screenshot(gui, tmp_path):
    paths = []

    def save_image(filename, width, height, background):
        paths.append(Path(filename))
        paths[-1].write_bytes(b"png")

    view = SimpleNamespace(saveImage=save_image)
    gui.Gui.activeDocument = lambda: SimpleNamespace(activeView=lambda: view)
    output = tmp_path / "client.png"
    files.screenshot(GUI, 10, output)
    assert output.read_bytes() == b"png"
    assert not paths[0].exists()


@pytest.mark.parametrize("fmt,module", [("step", "Part"), ("stl", "Mesh")])
def test_visible_geometry_export(gui, tmp_path, monkeypatch, fmt, module):
    def feature(visible=True, parent=None):
        return SimpleNamespace(Visibility=visible, Shape=SimpleNamespace(isNull=lambda: False),
                               getParentGeoFeatureGroup=lambda: parent)

    body = feature()
    body.isDerivedFrom = lambda kind: kind == "PartDesign::Body"
    objects = [body, feature(parent=body), feature(False)]
    gui.App.ActiveDocument = SimpleNamespace(Name="Model", Objects=objects, recompute=lambda: None)

    def export(objects, path):
        assert objects == [body]
        assert Path(path).suffix == f".{fmt}"
        Path(path).write_bytes(b"geometry")

    monkeypatch.setitem(sys.modules, module, SimpleNamespace(export=export))
    output = tmp_path / "local"
    files.export(GUI, 10, fmt, output)
    assert output.read_bytes() == b"geometry"


def test_named_document_copy(gui, tmp_path):
    def save_copy(path):
        Path(path).write_bytes(b"archive")

    doc = SimpleNamespace(Name="Plate", recompute=lambda: None, saveCopy=save_copy)
    gui.App.getDocument = {doc.Name: doc}.__getitem__
    output = tmp_path / "client.FCStd"
    result = files.export(GUI, 10, "fcstd", output, "Plate")
    assert result["document"] == "Plate"
    assert output.read_bytes() == b"archive"
