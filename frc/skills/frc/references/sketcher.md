# Sketcher: express design intent

Use the [plate](../examples/plate.py) when a dimension change must preserve a relationship.

1. Create a `Sketcher::SketchObject` in the Body. An unattached sketch starts on local XY. Use an origin plane or stable datum for other orientations.
2. Keep the indices returned by `addGeometry`. Join line endpoints (1 = start, 2 = end) with Coincident constraints. Anchor one corner to the origin (`-1, 1`). Add Horizontal and Vertical before dimensions.
3. Name driving dimensions with `renameConstraint`. Drive the circle center (point 3) from half the length and width. Use reference dimensions for measurements that are already determined.
4. Recompute and check `sketch.FullyConstrained`. If a constraint conflicts, inspect the last change before adding more. A fully constrained sketch can still have open or intersecting contours: verify the Pad too.

To widen the plate, edit the driving dimension with `sketch.setDatum("PlateWidth", App.Units.Quantity("60 mm"))` and recompute. The center should move from y = 25 to 30 mm.
