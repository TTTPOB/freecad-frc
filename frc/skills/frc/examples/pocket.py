"""Cut a centered blind circular seat in rectangular stock. Dimensions in mm."""
import Part
import Sketcher


doc = App.newDocument("Seat")
body = doc.addObject("PartDesign::Body", "Body")
stock = body.newObject("PartDesign::AdditiveBox", "Stock")
stock.Length, stock.Width, stock.Height = 48, 32, 12
profile = body.newObject("Sketcher::SketchObject", "SeatProfile")
# Local XY follows the top of the stock without a generated face reference.
profile.setExpression("Placement.Base.z", stock.Name + ".Height")
circle = profile.addGeometry(Part.Circle(App.Vector(24, 16, 0), App.Vector(0, 0, 1), 8))
for axis, size in (("DistanceX", "Length"), ("DistanceY", "Width")):
    dim = profile.addConstraint(Sketcher.Constraint(axis, circle, 3, stock.getPropertyByName(size).Value / 2))
    profile.setExpression(f"Constraints[{dim}]", f"{stock.Name}.{size} / 2")
dim = profile.addConstraint(Sketcher.Constraint("Diameter", circle, 16.0))
profile.renameConstraint(dim, "SeatDiameter")
doc.recompute()

seat = body.newObject("PartDesign::Pocket", "SeatCut")
seat.Profile = profile
seat.Length = 4
doc.recompute()
# Select only the full-height outside edges, not the seam inside the pocket.
outer = [f"Edge{i}" for i, edge in enumerate(seat.Shape.Edges, 1)
         if isinstance(edge.Curve, Part.Line)
         and abs(edge.BoundBox.ZLength - stock.Height.Value) < 1e-6]
if not profile.FullyConstrained or len(outer) != 4:
    raise ValueError("Check the seat constraints and stock corner selection")
rounded = body.newObject("PartDesign::Fillet", "CornerRounds")
rounded.Base = (seat, outer)
rounded.Radius = 3
for obj in (stock, profile, seat):
    obj.Visibility = False
doc.recompute()
shape = body.Shape
if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1 or body.Tip != rounded:
    raise ValueError("Expected a single solid ending in CornerRounds")
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
result.update(document=doc.Name, volume_mm3=shape.Volume, solids=len(shape.Solids))