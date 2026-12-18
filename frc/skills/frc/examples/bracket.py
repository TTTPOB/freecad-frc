"""Build an L bracket with a shared width and wall thickness."""
doc = App.newDocument("Bracket")
body = doc.addObject("PartDesign::Body", "Body")
base = body.newObject("PartDesign::AdditiveBox", "BasePlate")
base.Length = 70
base.Width = 40
base.Height = 6
doc.recompute()
wall = body.newObject("PartDesign::AdditiveBox", "Upright")
wall.setExpression("Length", base.Name + ".Height")
wall.setExpression("Width", base.Name + ".Width")
wall.Height = 55
base.Visibility = False
doc.recompute()
shape = body.Shape
if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1 or shape.Volume <= 0:
    raise ValueError("Expected one valid solid with positive volume")
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
result.update(document=doc.Name, volume_mm3=shape.Volume, solids=len(shape.Solids))
