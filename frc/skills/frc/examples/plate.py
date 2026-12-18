"""Pad an 80 x 50 mm plate with a centered through hole."""
import Part
import Sketcher

# Run with frc exec; App, Gui and result are provided by the server.
doc = App.newDocument("Plate")
body = doc.addObject("PartDesign::Body", "Body")
sketch = body.newObject("Sketcher::SketchObject", "Outline")
v = App.Vector
points = [v(0, 0, 0), v(80, 0, 0), v(80, 50, 0), v(0, 50, 0)]
for i in range(4):
    sketch.addGeometry(Part.LineSegment(points[i], points[(i + 1) % 4]))
for i in range(4):
    sketch.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
    sketch.addConstraint(Sketcher.Constraint("Horizontal" if i % 2 == 0 else "Vertical", i))
sketch.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
hole = sketch.addGeometry(Part.Circle(v(40, 25, 0), v(0, 0, 1), 6))
for name, args in [
    ("PlateLength", ("DistanceX", 0, 80.0)),
    ("PlateWidth", ("DistanceY", 1, 50.0)),
    ("BoreDiameter", ("Diameter", hole, 12.0)),
]:
    index = sketch.addConstraint(Sketcher.Constraint(*args))
    sketch.renameConstraint(index, name)
for axis, size, center in [("X", "PlateLength", 40.0), ("Y", "PlateWidth", 25.0)]:
    index = sketch.addConstraint(Sketcher.Constraint("Distance" + axis, hole, 3, center))
    sketch.setExpression(f"Constraints[{index}]", f"Constraints.{size} / 2")
doc.recompute()
if not sketch.FullyConstrained:
    raise ValueError("Check the outline constraints")
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = sketch
pad.Length = 8
sketch.Visibility = False
doc.recompute()
shape = body.Shape
if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1 or shape.Volume <= 0:
    raise ValueError("Expected one valid solid with positive volume")
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
result.update(document=doc.Name, volume_mm3=shape.Volume, solids=len(shape.Solids))
