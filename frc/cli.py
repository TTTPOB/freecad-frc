"""Command line for a running FreeCAD GUI."""

import argparse
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, addon, files, freecad, launch, output, paths, selection, skill, transport
from .config import load_config
from .errors import FrcError, LocalError, UsageError


def _timeout(value):
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("expected positive finite seconds")
    return seconds


def _parser():
    p = output.JsonArgumentParser(prog="frc", description=__doc__)
    p.add_argument("-i", "--instance", help="target instance name")
    p.add_argument("--version", action="version", version=f"frc {__version__}")
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("config", help="locate configuration").add_argument("action", choices=["path"])
    commands.add_parser("instances", help="probe all configured endpoints")
    commands.add_parser("use", help="select an instance for this session").add_argument("name")
    setup = commands.add_parser("setup", help="install addon or agent skill").add_subparsers(
        dest="component", required=True)
    for name in ("skill", "addon"):
        install = setup.add_parser(name)
        install.add_argument("--dest", type=Path, help="skill directory or FreeCAD Mod directory")
        install.add_argument("--force", action="store_true", help="replace existing installation")
        if name == "skill":
            install.add_argument("target", choices=skill.TARGETS)
        else:
            install.add_argument("--source", type=Path, help="local addon or repository directory")
            install.add_argument("--auto-start", action="store_true", help="start RPC when FreeCAD opens")

    def command(name, help_text, timeout=60):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--timeout", type=_timeout, default=timeout, metavar="SECONDS")
        return sub

    command("info", "inspect FreeCAD and its open documents", 10)
    command("doctor", "check RPC health without executing a script", 5)
    for action in ("start", "stop"):
        command(action, f"{action} a managed FreeCAD instance", 60 if action == "start" else 10).add_argument(
            "name", nargs="?")
    run = command("exec", "run Python in FreeCAD")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("script", nargs="?", help="local UTF-8 file, or - for stdin")
    source.add_argument("-c", "--code", help="inline Python")
    source.add_argument("--file", type=Path)
    source.add_argument("--stdin", action="store_true")
    run.add_argument("--async", dest="asynchronous", action="store_true", help="submit background computation")
    run.add_argument("--rollback", action="store_true", help="request best-effort document rollback on failure")
    job = command("job", "query a GUI task or background job")
    job.add_argument("action", choices=["status", "result"])
    job.add_argument("id")
    job.add_argument("--kind", choices=["task", "async"], default="task")
    shot = command("screenshot", "save active view as a client PNG")
    shot.add_argument("-o", "--output", type=Path, required=True)
    up = command("upload", "copy a client file to a FreeCAD host path")
    up.add_argument("source", type=Path)
    up.add_argument("remote")
    down = command("download", "copy a FreeCAD host file to the client")
    down.add_argument("remote")
    down.add_argument("-o", "--output", type=Path, required=True)
    export = command("export", "export a document to the client")
    export.add_argument("--format", choices=["step", "stl", "fcstd"], required=True)
    export.add_argument("--doc", help="internal document name (default: active)")
    export.add_argument("-o", "--output", type=Path, required=True)
    return p


def _read_script(args):
    if args.code is not None:
        return args.code
    try:
        if args.stdin or args.script == "-":
            return sys.stdin.read()
        return (args.file or Path(args.script)).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise LocalError("script_read_failed", str(exc), stage="input") from exc


def _probe(instance):
    row = dict(name=instance.name, host=instance.host, port=instance.port)
    try:
        status = transport.call(instance, 3, "get_rpc_status")
    except FrcError as exc:
        return dict(row, reachable=False, error=exc.code)
    return dict(row, reachable=True, addon_version=status.get("addon_version"),
                quiescent=status.get("quiescent"))


def _run(args, instance):
    t = args.timeout
    match args.command:
        case "doctor":
            status = transport.call(instance, t, "get_rpc_status")
            return dict(host=instance.host, port=instance.port, status=status,
                        tested_protocol=status.get("protocol_version") == 7)
        case "info":
            code = (Path(__file__).parent / "snippets/info.py.txt").read_text(encoding="utf-8")
            return freecad.execute(instance, t, code)["result"]
        case "exec":
            return freecad.execute(instance, t, _read_script(args), asynchronous=args.asynchronous,
                                   rollback=args.rollback)
        case "job":
            return freecad.job(instance, t, args.kind, args.id, result=args.action == "result")
        case "start":
            return launch.start(instance, t)
        case "stop":
            return launch.stop(instance, t)
        case "screenshot":
            return files.screenshot(instance, t, args.output)
        case "upload":
            return files.upload(instance, t, args.source, args.remote)
        case "download":
            return files.download(instance, t, args.remote, args.output)
        case "export":
            return files.export(instance, t, args.format, args.output, args.doc)


def main(argv=None):
    name = source = None
    try:
        args = _parser().parse_args(argv)
        if args.command == "config":
            return output.emit_ok({"path": str(paths.config_path())})
        if args.command == "setup":
            if args.component == "skill":
                return output.emit_ok(skill.install_skill(args.target, dest=args.dest, force=args.force))
            return output.emit_ok(addon.install(args.dest, args.source, args.force, args.auto_start))
        config = load_config()
        if args.command == "instances":
            with ThreadPoolExecutor(max_workers=8) as pool:
                return output.emit_ok({"instances": list(pool.map(_probe, config.instances.values()))})
        if args.command == "use":
            selection.use_instance(config, args.name)
            return output.emit_ok({"selected": args.name}, instance=args.name, source="use")
        target = getattr(args, "name", None)
        if target and args.instance and target != args.instance:
            raise UsageError("conflicting_instance", "Specify one instance", stage="arguments")
        instance, source = selection.resolve_instance(config, target or args.instance)
        name = instance.name
        return output.emit_ok(_run(args, instance), instance=name, source=source)
    except FrcError as exc:
        return output.emit_error(exc, instance=name, source=source)
    except KeyboardInterrupt:
        return output.emit_interrupted(instance=name, source=source)