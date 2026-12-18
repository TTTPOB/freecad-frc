# Native Assembly in FreeCAD 1.1.3

Use the synchronous `frc exec` GUI path. An `App::Link` is an occurrence; move the link, not its source Body. A joint constrains **two local coordinate frames**. Ground one occurrence to remove global motion. A static placement alone creates no joint.

## Build a solved two-part assembly

Run the block as one script. It creates a new document. The base is 10 mm high; the 6 mm arm rests on it. The selected planar faces supply the Z axes and the matching corners supply the pivot. The example uses unrotated stock, an identity assembly placement and one feature per Body.

```python
import JointObject

kind = "Fixed"
doc = App.newDocument("JointDemo")
asm = doc.addObject("Assembly::AssemblyObject", "Assembly")
asm.Type = "Assembly"
group = asm.newObject("Assembly::JointGroup", "Joints")

def component(name, width, height):
    body = doc.addObject("PartDesign::Body", name)
    box = body.newObject("PartDesign::AdditiveBox", "Stock")
    box.Length, box.Width, box.Height = width, width, height
    link = asm.newObject("App::Link", name + "Link")
    link.LinkedObject = body
    body.Visibility = False
    return link

def corner(link, z):
    body = link.LinkedObject
    tip = body.Tip
    shape = tip.Shape
    face, = [i for i, f in enumerate(shape.Faces, 1)
             if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z - z) < 1e-6]
    vertex, = [i for i, v in enumerate(shape.Vertexes, 1)
               if (v.Point - App.Vector(0, 0, z)).Length < 1e-6]
    prefix = f"{body.Name}.{tip.Name}."
    return [link, [prefix + f"Face{face}", prefix + f"Vertex{vertex}"]]

base = component("Base", 40, 10)
arm = component("Arm", 16, 6)
arm.Placement = App.Placement(App.Vector(50, 0, 10), App.Rotation())
doc.recompute()
ground = group.newObject("App::FeaturePython", "Ground")
JointObject.GroundedJoint(ground, base)
JointObject.ViewProviderGroundedJoint(ground.ViewObject)
joint = group.newObject("App::FeaturePython", "Mate")
JointObject.Joint(joint, JointObject.JointTypes.index(kind))
JointObject.ViewProviderJoint(joint.ViewObject)
joint.Proxy.setJointConnectors(joint, [corner(arm, 0), corner(base, 10)])
doc.recompute()
status = asm.solve()
doc.recompute()
bb = arm.Shape.BoundBox
result.update(document=doc.Name, status=status, z=[bb.ZMin, bb.ZMax],
              gap=arm.Shape.distToShape(base.Shape)[0],
              overlap=arm.Shape.common(base.Shape).Volume)
```

Expected: `status=0`, Z extent `[10,16]`, zero gap and zero common volume. Use a tolerance for solver residue. Check the **link** shapes, not the source bodies at their modeling origins. For nested assemblies bring both occurrences into the same world frame before comparing them. `common().Volume` detects material overlap; zero distance alone also describes valid contact.

## Reference paths and orientation

`setJointConnectors` takes a pair of `[occurrence, [face_path, vertex_path]]` values. Build paths from internal `Name` values: the second box here is typically `Stock001`, not `Stock`. Look up both subelements on the same feature. Vertex numbers are global to its Shape, not positions within `face.Vertexes`. For a direct `Part::Box` occurrence the names can be bare `FaceN` and `VertexM`.

Inspect `joint.Reference1`, `Reference2`, `Placement1` and `Placement2` after recompute. FreeCAD can normalize a link path on reload. In this example even an incorrect prefix could resolve, so neither literal string equality nor solver status proves the intended interface was chosen. If a part is on the wrong side, inspect the two normals and frame rotations before changing an offset.

## Check degrees of freedom by perturbing a link

Change `kind` in the first block, then append this probe **in the same invocation**. The seed adds lateral error, 3 mm of axial travel and 30° of yaw. A correct joint removes only forbidden motion. These are measured results for the frames above, not universal world axes.

```python
arm.Placement = App.Placement(App.Vector(2, 0, 13), App.Rotation(App.Vector(0, 0, 1), 30))
doc.recompute()
result["solve2"] = asm.solve()
doc.recompute()
result["position"] = list(arm.Placement.Base)
result["yaw_deg"] = arm.Placement.Rotation.toEuler()[0]
```

| `kind` | Final XYZ (mm) | Yaw | Remaining motion |
| --- | --- | --- | --- |
| Fixed | 0, 0, 10 | 0° | none |
| Revolute | 0, 0, 10 | 30° | rotation about Z |
| Slider | 0, 0, 13 | 0° | translation along Z |
| Cylindrical | 0, 0, 13 | 30° | rotation and translation |

Use `JointObject.JointTypes.index(kind)` rather than a guessed integer. The 1.1.3 build tested here has no `JointObject.RigidGroupJoint`.

## Drive an offset and check persistence

Append this to the **Fixed** example before saving. `Offset2` is relative to its connector: +X here moves the arm along world +X, but swapping references or changing frames can change that direction.

```python
joint.addProperty("App::PropertyLength", "Shift", "Dimensions")
joint.Shift = 7
joint.setExpression("Offset2.Base.x", "Shift")
doc.recompute()
asm.solve()
doc.recompute()
result["arm_x"] = arm.Placement.Base.x  # 7 mm
```

Save to a fresh host path with `doc.saveAs(path)`. Close and reopen the test document. With that document active, run this separately:

```python
d = App.ActiveDocument
d.Mate.Shift = 9
d.recompute()
result["status"] = d.Assembly.solve()
d.recompute()
result["arm_x"] = d.ArmLink.Placement.Base.x  # 9 mm
result["errors"] = {o.Name: o.getStatusString() for o in d.Objects if "Invalid" in o.State}
```

**GUI failure reproduced on 1.1.3:** omitting the view providers produced a valid first solve. After reopening, the shift updated to 9 but the arm stayed at 7, `solve()` returned 0 and `Mate` reported `'int' object has no attribute 'redrawJointPlacements'`. Bind both providers at creation as shown above. Check for invalid features after reopening and verify a changed dimension actually moves the occurrence.

## External FCStd components

Save the assembly document and each component to separate named host files before assigning cross-document links. Keep the assembly document in a variable; opening a part changes `App.ActiveDocument`. For each component, create the Body in its part document, recompute and save that document, then set the assembly occurrence's `LinkedObject` to that Body. Save the assembly again after solving.

Reopen the assembly from disk and check each `link.LinkedObject.Document.FileName`, the solved positions and invalid states. In the two-file component test, reopening restored both links and the arm at `(0,0,10)`. Deliver the referenced files with their relative layout; `frc export --format fcstd` copies one document, not its dependencies.

## Attribution

Adapted from [Robert Ziegler's Assembly examples](https://github.com/rziegler42/project-workbench/blob/ed75412148d045c48561e2334ad74a90371cc87a/packages/workbench/freecad/harness/neutral/skills/freecad-assembly/reference.md). GUI behavior and measurements above were checked separately on Windows FreeCAD 1.1.3.

```text
MIT License

Copyright (c) 2026 Robert Ziegler

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
