# PartDesign: one continuous solid

Create a `PartDesign::Body` for each independent part. Use `body.newObject` so features join its history. Recompute between dependent features and inspect `body.Tip` after each operation.

- For a constant cross section, use a closed sketch and `PartDesign::Pad`. Set `Profile` to the sketch and `Length` to the extrusion depth. Nested loops form through openings.
- For a later cut, use a second sketch and `PartDesign::Pocket`. Check that the removal direction intersects material. Prefer a through-all cut when the depth should follow stock changes.
- For rectangular stock, use additive primitives. In the [bracket](../examples/bracket.py), the upright overlaps the base at the origin. Its Length follows base Height and its Width follows base Width. Change base Height to 8 mm and check both legs.

Hide source sketches and preceding features. Apply edge treatments last; after changing upstream dimensions, recheck which edges they affect.
