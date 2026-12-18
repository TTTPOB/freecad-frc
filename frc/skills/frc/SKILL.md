---
name: frc
description: Use the frc CLI to inspect and edit a running FreeCAD instance, build parametric parts with Sketcher, PartDesign or Part, assemble components with native Assembly joints, verify geometry, capture views and export files.
---

# FreeCAD with frc

1. Run `frc info` before editing. If the target is unclear, run `frc instances` and `frc use NAME`. For connection failures run `frc doctor`.
2. Inspect the document before changing it. Use internal names for lookups; labels can repeat.

```sh
frc exec -c 'd = App.ActiveDocument; result.update(document=d.Name if d else None, objects=[(o.Name, o.Label, o.TypeId) for o in d.Objects] if d else [])'
```

3. Choose a feature type that preserves the intended edits. Use `frc exec FILE` for a local Python script or `frc exec -` for stdin. Code runs inside FreeCAD with `App`, `Gui` and a result dictionary. Put JSON-friendly values in `result`. Resolve the document on each call rather than relying on old variables.
4. [Validate the model](references/validation.md), then capture or export the intended active document. Use a fresh output path.

```sh
frc screenshot -o view.png
frc export --format fcstd -o model.FCStd
frc export --format step -o model.step
frc export --format stl -o model.stl
```

Keep FCStd for editable history, STEP for solid exchange and STL for a mesh.

## Opening existing files

Check whether the file is already open by comparing document `FileName`
values with the target path. Reuse the matching document when available.

- For projects the user will continue working on, prefer `Gui.loadFile(path)`.
  This also updates FreeCAD's recent files and working directory.
- For temporary inspection or background validation, use
  `App.openDocument(path, hidden=True)`.

`Gui.loadFile()` returns `None`. After opening, identify the document by
its `FileName` before working with it.

## Choose a starting point

For native assemblies, component links, joints or motion checks, read [Assembly](references/assembly.md) before creating or editing constraints.

From this skill's directory, search by feature or constraint. Use Sketcher for constrained profiles, PartDesign for a single solid with ordered features, and Part for independently editable operands.

```sh
rg -n -i 'pocket|fillet|sketcher|boolean|distToShape' references examples
fd -e py examples
```

Inspect the matching script before running `frc exec PATH`. Examples open new unsaved documents; dimensions are in mm.

When FreeCAD is in the background, `frc` asks Qt to suppress main-window activation during synchronous scripts. Let it finish before asking the user to interact with the window.

## Interrupted work

A timeout can leave edits running or partially applied. Do not resubmit blindly. If given an ID, use `frc job status ID --kind task` and `frc job result ID --kind task` for a GUI task; use `--kind async` for an async job. Inspect the document before deciding what remains.
