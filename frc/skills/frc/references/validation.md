# Validate before export

Recompute and read the final Body or boolean, not an intermediate sketch. This probe expects the active document from one of the examples. Replace the name for another model.

```sh
frc exec - <<'PY'
d = App.ActiveDocument
d.recompute()
obj = d.getObject("Body") or d.getObject("SteppedShaft")
shape = obj.Shape
if shape.isNull():
    raise ValueError("No shape; inspect the first failed feature")
b = shape.BoundBox
result.update(name=obj.Name, valid=shape.isValid(), solids=len(shape.Solids),
              volume_mm3=shape.Volume, size_mm=[b.XLength, b.YLength, b.ZLength],
              invalid=[o.Name for o in d.Objects if "Invalid" in o.State])
PY
```

Expect a valid shape, one solid, no invalid features and positive volume. Compare against the design, allowing for floating-point tolerance:

| Example | XYZ extents (mm) | Volume (mm³) |
| --- | --- | --- |
| Plate | 80 × 50 × 8 | (80 × 50 − π × 6²) × 8 |
| Bracket | 70 × 40 × 55 | 40 × 6 × (70 + 55 − 6) |
| Shaft | 36 × 36 × 85 | π × (18² × 25 + 10² × 60) |
| Seat | 48 × 32 × 12 | (48 × 32 − (4 − π) × 3²) × 12 − π × 8² × 4 |

On a working copy, change a driving dimension and verify its dependents, then restore the intended values and recompute. Inspect the view for misplaced holes, reversed cuts or visible operands. Report measured values and state any checks you could not run.
