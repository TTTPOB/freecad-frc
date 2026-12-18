# PartDesign: one continuous solid

Create a `PartDesign::Body` for each independent part. Use `body.newObject` so features join its history. Recompute between dependent features and inspect `body.Tip` after each operation.

- For a constant cross section, use a closed sketch and `PartDesign::Pad`. Set `Profile` to the sketch and `Length` to the extrusion depth. Nested loops form through openings.
- For a later cut, use a second sketch and `PartDesign::Pocket`. Check that the removal direction intersects material. Prefer a through-all cut when the depth should follow stock changes.
- For rectangular stock, use additive primitives. In the [bracket](../examples/bracket.py), the upright overlaps the base at the origin. Its Length follows base Height and its Width follows base Width. Change base Height to 8 mm and check both legs.

## Pocket whose sketch follows the stock

The [seat example](../examples/pocket.py) builds the profile on local XY and drives `Placement.Base.z` from the stock height. This works for an unattached sketch on a box at the Body origin. For a mapped sketch use `AttachmentOffset` in its support frame instead. A default Pocket removes material opposite the sketch normal. If nothing is removed, check the sketch plane and `Reversed` before increasing the depth.

For a native fillet, `rounded.Base = (seat, ["Edge1", ...])` uses **one-based names**, unlike the zero-based `Shape.Edges` list. Generate those names from the current input feature, not the Body after adding the fillet. The example uses full-height lines to exclude the shorter cylindrical seam of the blind pocket. Re-evaluate the predicate for through holes: their seams can span the full height too.

To check the example after changing stock dimensions, run this in the active seat document:

```python
import math
d = App.ActiveDocument
d.Stock.Length = 60
d.Stock.Height = 18
d.recompute()
s = d.Body.Shape
r = d.CornerRounds.Radius.Value
bore = d.SeatProfile.getDatum("SeatDiameter").Value / 2
area = d.Stock.Length.Value * d.Stock.Width.Value - (4 - math.pi) * r**2
expected = area * d.Stock.Height.Value - math.pi * bore**2 * d.SeatCut.Length.Value
result.update(valid=s.isValid(), centered=d.SeatProfile.Geometry[0].Center.x == 30,
              volume_matches=math.isclose(s.Volume, expected), tip=d.Body.Tip.Name)
```
