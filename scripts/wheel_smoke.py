"""Check installed package data without FreeCAD or a source checkout on sys.path."""

import subprocess
import sys
import tempfile
from pathlib import Path

from frc import cli, skill

with tempfile.TemporaryDirectory() as directory:
    target = Path(directory) / "frc"
    files = skill.install_skill("dsh", dest=target)["files"]
    assert "SKILL.md" in files
    notice = (target / "LICENSE.freecad-3dprint").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 Nicholas Lim" in notice and "THE SOFTWARE IS PROVIDED" in notice
    assert any(target.glob("examples/*.py")) and any(target.glob("references/*.md"))
    package = Path(cli.__file__).parent
    for path in ("info", "files/export", "files/screenshot", "launch/start", "launch/stop", "exec"):
        assert (package / "snippets" / (path + ".py.txt")).is_file()
    exe = Path(sys.executable).with_name("frc.exe" if sys.platform == "win32" else "frc")
    subprocess.run([exe, "--version"], check=True)