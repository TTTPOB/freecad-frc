# Part: linked solids and booleans

Use document primitives when the operands should remain independently editable. In the [shaft](../examples/shaft.py), two cylinders share the Z axis. Their radii are independent. The journal's local Z offset follows the shoulder height via an expression, so the mating faces stay coincident.

- For a union, set the Base and Tool links of a `Part::Fuse`. For subtraction use `Part::Cut` with the stock as Base and cutter as Tool.
- Recompute before reading Shape. Hide the operands and inspect the boolean result. A compound can contain separate solids even if the viewport looks correct.
- Change shoulder Height from 25 to 30 mm. The journal should start at z = 30 mm and the total length should become 90 mm.

Assigning a computed shape to a plain `Part::Feature` stores a snapshot. Keep the linked objects when the user needs to resize the design later.
