# Part geometry: profiles, booleans and topology queries

Adapted from [FreeCAD Part scripting reference](https://github.com/nicholaslimck/freecad-3dprint/blob/b147f03cac62c64ebc3aad112fd88026eb9d9add/skills/freecad-3dprint/references/freecad-api.md) by Nicholas Lim, © 2026 Nicholas Lim, [MIT](../LICENSE.freecad-3dprint). Examples tested with FreeCAD 1.1.3. Each block runs independently with `frc exec -`. Dimensions are mm; rotation angles are degrees.

## Turn edges into a solid

`makeCircle` returns an Edge. `Wire` connects edges, `Face` fills a planar boundary, and extruding the face produces a solid. Extruding just the wire gives walls. For a closed polygon, repeat the first point at the end.

```python
import Part
V = App.Vector
arc = Part.Arc(V(-6, 0, 0), V(0, 6, 0), V(6, 0, 0)).toShape()
chord = Part.LineSegment(V(6, 0, 0), V(-6, 0, 0)).toShape()
section = Part.Wire([arc, chord])
assert section.isClosed()
prism = Part.Face(section).extrude(V(0, 0, 5))
result.update(volume=prism.Volume, solids=len(prism.Solids))  # 90π, 1
```

`Part.makeLoft(profiles, True)` needs closed section wires for a solid. Keep seams aligned to avoid twisted lofts. For a turned profile use `face.revolve(origin, axis, 360)` with the face in a plane containing the axis and entirely on one side of it.

```python
import Part
V = App.Vector
profiles = [Part.Wire([Part.makeCircle(r, V(0, 0, z))]) for r, z in [(8, 0), (4, 12)]]
loft = Part.makeLoft(profiles, True)
ring = Part.Face(Part.makePolygon([V(4,0,0), V(8,0,0), V(8,0,3), V(4,0,3), V(4,0,0)]))
turned = ring.revolve(V(0,0,0), V(0,0,1), 360)
result.update(loft=loft.Volume, ring=turned.Volume)  # 448π, 144π
```

## Pattern a cutter without moving the seed

`translate` and `rotate` mutate a shape. Copy before positioning each tool. `mirror(point, plane_normal)` returns a new shape. A cylinder starts at the center of its base and extends along the axis. For through holes, extend tools past both faces; the 0.1 mm margin below is axial, not a diameter allowance.

```python
import Part
V = App.Vector
stock = Part.makeCylinder(20, 5)
seed = Part.makeCylinder(2, 5.2, V(0, 0, -0.1))
tools = []
for angle in range(0, 360, 60):
    tool = seed.copy()
    tool.translate(V(14, 0, 0))
    tool.rotate(V(0, 0, 0), V(0, 0, 1), angle)
    tools.append(tool)
plate = stock.cut(tools).removeSplitter()
plate.check(True)
result.update(volume=plate.Volume, solids=len(plate.Solids))  # 1880π, 1
```

`cut`, `fuse`, `common` and `removeSplitter` return shapes. `removeSplitter()` can merge coplanar faces and change subelement numbering. Re-select edges on the returned shape. A missed cutter can leave a **valid, unchanged** solid: check removed volume or probe the intended hole with `shape.isInside(point, tolerance, False)` away from the boundary.

## Select a rim, round corners, open a shell

On planar faces the normal is constant. For a curved surface, `normalAt(u, v)` takes surface parameters, not XYZ coordinates. Use `face.ParameterRange` to choose a sample and check the surface type before interpreting it.

```python
import Part
s = Part.makeBox(40, 24, 12)
uprights = [e for e in s.Edges if isinstance(e.Curve, Part.Line)
            and abs(e.BoundBox.ZLength - 12) < 1e-6]
assert len(uprights) == 4
rounded = s.makeFillet(3, uprights)
top = max((f for f in rounded.Faces if isinstance(f.Surface, Part.Plane)
           and f.normalAt(0, 0).z > 0.999999), key=lambda f: f.CenterOfMass.z)
beveled = rounded.makeChamfer(0.5, top.OuterWire.Edges)
tray = rounded.makeThickness([top], -1.5, 0.001)
result.update(bevel_valid=beveled.isValid(), tray_valid=tray.isValid(), tray_solids=len(tray.Solids))
```

The bevel and tray above are alternatives made from **the same input**. To shell the beveled part, find its new top face first. `makeThickness` removes the listed faces; negative thickness offsets inward. Tight internal radii can make the offset self-intersect. For a rectangular tray, subtract a smaller box extending through the opening instead.

## Distinguish a gap, touching faces and overlap

`distToShape(other)[0]` measures minimum boundary distance. Zero alone does not establish interference. For solids, compare common volume too; a fully contained solid can have positive boundary distance and still overlap.

```python
import Part
fixed = Part.makeBox(10, 10, 10)
for x in (12, 10, 8):
    moving = Part.makeBox(10, 10, 10, App.Vector(x, 0, 0))
    result[str(x)] = [fixed.distToShape(moving)[0], fixed.common(moving).Volume]
# [2, 0], [0, 0], [0, 200] in mm and mm³
```

## Diagnose OCCT failures

| Symptom | First discriminating check |
| --- | --- |
| `Failed to create face from wire` | Test `wire.isClosed()`, then look for nonplanar vertices or self-intersections. |
| `BRep_API: command not done` on fillet | Try one edge from the current shape at a smaller radius. If it works, restore the radius and add edges individually. |
| Unexpected solid count | Inspect `[(s.Volume, s.CenterOfMass) for s in shape.Solids]`. A compound can be valid despite disconnected material. |
| Invalid boolean | Check each operand with `isNull()` then `check(True)` for BOP diagnostics. Inspect placements and tangent contacts before adjusting the cutter. |
| No visible object | `Part.makeBox` and shape operations return in-memory geometry. `Part.show(shape)` adds a snapshot to the active document; use native features for editable history. |