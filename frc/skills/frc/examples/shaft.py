"""Fuse two coaxial steps; moving the shoulder keeps the ends in contact."""
doc = App.newDocument("Shaft")
shoulder = doc.addObject("Part::Cylinder", "Shoulder")
shoulder.Radius = 18
shoulder.Height = 25
journal = doc.addObject("Part::Cylinder", "Journal")
journal.Radius = 10
journal.Height = 60
journal.setExpression("Placement.Base.z", shoulder.Name + ".Height")
shaft = doc.addObject("Part::Fuse", "SteppedShaft")
shaft.Base = shoulder
shaft.Tool = journal
shoulder.Visibility = journal.Visibility = False
doc.recompute()
shape = shaft.Shape
if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1 or shape.Volume <= 0:
    raise ValueError("Expected one valid solid with positive volume")
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
result.update(document=doc.Name, volume_mm3=shape.Volume, solids=len(shape.Solids))
