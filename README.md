# frc — FreeCAD from the command line

`frc` runs Python in a live FreeCAD desktop. Inspect an open document, build editable features, save a view, or export a model from a terminal or coding agent. The model stays open in FreeCAD for interactive editing.

The Python 3.11+ client uses the standard library to talk directly to the [FreeCADMCP workbench](https://github.com/neka-nat/freecad-mcp/tree/987dfb4b929535db18e69bd5b714b905e94e9af4/addon/FreeCADMCP) over XML-RPC. FreeCAD supplies its own Python, geometry kernel and GUI. No external MCP server is required.

## Get connected

Install [uv](https://docs.astral.sh/uv/) and FreeCAD 1.1. Run this in the terminal where you want to use `frc`:

```sh
uv tool install git+https://github.com/TTTPOB/freecad-frc
frc --version
```

Choose **one** installation command for the desktop that runs FreeCAD:

```sh
# FreeCAD runs on the same OS as frc
frc setup addon
```

```sh
# frc in WSL, FreeCAD on Windows (Bash)
appdata=$(powershell.exe -NoProfile -Command '$env:APPDATA' | tr -d '\r')
frc setup addon --dest "$(wslpath -u "$appdata")/FreeCAD/v1-1/Mod"
```

The installer downloads a pinned revision into `Mod/FreeCADMCP`. For a custom profile, use the `Mod` directory under `App.getUserAppDataDir()` from FreeCAD's Python console. For an offline install pass `--source PATH` pointing to the upstream checkout or addon directory. Existing installations require `--force` to replace.

1. Save your work and restart FreeCAD so it loads the workbench.
2. In FreeCAD, use the MCP menu's **Start RPC Server** command. For automatic startup on future launches, enable **Auto-Start Server** or pass `--auto-start` during installation.
3. Run `frc doctor` to check the listener, then `frc info` to check the GUI and list open documents.

The default address is `127.0.0.1:9875`. **The endpoint runs Python with your desktop account's privileges.** Keep it on loopback. For another machine, forward the port over SSH. For WSL, verify that Windows localhost is reachable from Linux; mirrored networking supports this. If the addon requires authentication, supply the token through `FRC_TOKEN`.

## Make an editable part

Run this in Bash. It creates a new document with a native box feature and returns its volume in mm³.

```sh
frc exec - <<'PY'
doc = App.newDocument("Demo")
box = doc.addObject("Part::Box", "Base")
box.Length, box.Width, box.Height = 100, 60, 10
doc.recompute()
view = Gui.activeDocument().activeView()
view.viewAxonometric()
view.fitAll()
result.update(document=doc.Name, volume_mm3=box.Shape.Volume)
PY
```

With the default configuration and no other document named Demo:

```json
{"instance":"local","instance_source":"implicit","result":{"document":"Demo","volume_mm3":60000.0},"stdout":"","stderr":""}
```

```sh
frc screenshot -o preview.png
frc export --format fcstd -o demo.FCStd
frc export --format step -o demo.step
frc export --format stl -o demo.stl
```

The screenshot captures the current 3D view at 1280 × 960. FCStd saves an editable copy without changing the open document's path. STEP and STL use visible shapes, omitting intermediate features inside a Body. These exports target simple parts; verify component placement and visibility separately for assemblies. Use `--doc NAME` for an internal document name instead of the active document.

## Run scripts and install the agent skill

```sh
frc exec -c 'result["names"] = list(App.listDocuments())'
frc exec design.py
frc exec --rollback edit.py
frc setup skill dsh
```

`exec` reads a local UTF-8 file, inline code (`-c`), or stdin (`-`). `--file PATH` and `--stdin` are also accepted. Synchronous scripts receive `App`, `Gui`, `FreeCAD`, `FreeCADGui` and a fresh `result` dictionary. Return JSON-compatible values, not FreeCAD objects. Script variables are local to that invocation; documents remain open. `--rollback` requests best-effort undo of document edits on failure. It cannot undo filesystem writes or restore closed documents.

Install the skill for `dsh`, `codex`, `claude` or `opencode`. `--dest` selects the complete skill directory. Reinstalling preserves local edits unless you pass `--force`. From the installed skill directory, use `fd -e py examples` to find runnable scripts and `rg -n 'constraint' references` to find modeling guidance.

On Windows, if FreeCAD is in the background when a synchronous script starts, `frc` temporarily prevents the main window from taking focus as documents switch. The view still updates. Wait for the script to finish before activating FreeCAD manually. This does not cover asynchronous jobs or delayed GUI callbacks.

### Client paths and FreeCAD paths

`-o` writes on the client. Paths used by a script run inside FreeCAD refer to the desktop machine. Upload and download take an explicit host path:

```sh
frc upload input.step 'C:/Temp/input.step'
frc download 'C:/Temp/output.FCStd' -o output.FCStd
```

Use fresh paths: these operations can overwrite files. Transfers buffer the entire file in memory and encode it as base64. Use a shared directory or a separate file transfer tool for large models.

## Choose or launch a desktop

`frc config path` prints the location of the optional TOML configuration. Without a file, only `local` exists. With a file, define every endpoint you need. The following example uses Windows FreeCAD from WSL:

```toml
[instances.gui]
host = "127.0.0.1"
port = 9875
launch = ["/mnt/c/Program Files/FreeCAD 1.1/bin/freecad.exe"]

[instances.second]
host = "127.0.0.1"
port = 9876
```

```sh
frc instances
frc -i gui info
frc use gui
frc start gui
frc stop gui
```

- Selection order: `-i NAME`, `FRC_INSTANCE`, the choice saved by `frc use NAME` for `DSH_SESSION_ID`, then the only configured instance. In an ordinary shell use the flag or environment variable.
- `start` needs a free port, an installed addon and a `launch` argument array. It appends a temporary startup macro that selects the configured port. Keep addon auto-start off when managing multiple desktops. `stop` checks the recorded process and requests normal GUI closure. Resolve save prompts on the desktop. A manually opened FreeCAD is not managed by `stop`.
- Override directories with `FRC_CONFIG_DIR` and `FRC_STATE_DIR`. The state database is `state.db` under the state directory (default on Linux: `$XDG_STATE_HOME/frc` or `~/.local/state/frc`). If `DSH_SQLITE_BROKER` is set, the host must allow this database. `start` checks write access before opening a window. `-i` can target an existing endpoint without a session write.

## Timeouts and recovery

`frc exec --timeout 120 design.py` sets a wait budget in seconds. A timeout **does not cancel running edits**. If the error includes a `task_id`, pass the exact ID to:

```sh
frc job status ID
frc job result ID
```

The addon limits retained GUI results to 65,536 characters. If the result was truncated, the connection broke before an ID arrived, or FreeCAD restarted, inspect the document before resubmitting. `frc` does not automatically repeat a lost request.

For independent background geometry calculations use `frc exec --async compute.py`, then `frc job status ID --kind async` or `frc job result ID --kind async`. The latter returns completion metadata, not the script dictionary. Use the addon's `commit(fn)` to access the document or view on the GUI thread. Only one script can run at a time per instance. See [upstream execution rules](https://github.com/neka-nat/freecad-mcp/blob/987dfb4b929535db18e69bd5b714b905e94e9af4/docs/execution.md).

### Output and diagnostics

Commands emit a single JSON object on stdout for success or stderr for failure, except help and version text. Errors include `stage`, `code` and `message`. When present, check `mutation_outcome` before retrying. `doctor` reports RPC status, dispatch health and whether the protocol matches the tested version. A listening server can still be busy or restrict script access.

| Exit | Meaning |
| --- | --- |
| 0 | Success |
| 1 | FreeCAD or RPC operation failed |
| 2 | Invalid arguments |
| 3 | Connection failed before sending |
| 4 | Timeout after connecting |
| 5 | Configuration, selection or state error |
| 6 | Missing or invalid reply |
| 7 | Local input, installation or filesystem error |
| 130 | Interrupted |

## Development

```sh
uv sync --locked
uv run pytest
uv build
```

Tests use local fixtures and loopback servers. Desktop checks used Windows FreeCAD 1.1.3, FreeCADMCP 0.1.34 (protocol 7) and a WSL client. The sample parts produced valid single-solid STEP round trips. Reopening the plate's FCStd copy and changing its length from 80 to 100 mm preserved a fully constrained sketch.

Find design decisions by running `rg '^# ADR ' docs/adr` from the repository root.