# Sketches

Every sketch is fully constrained: 0 degrees of freedom, no conflicting,
redundant or malformed constraint. A sketch with freedom left moves when
the solver is nudged by an unrelated change, and the model changes shape
without anyone asking. `Model.save()` and `check_model.py` refuse one.

## The library's profiles

`fclib.Sketch` draws profiles that are fully constrained on their own.
Every size and centre is an expression (`D.NAME`, arithmetic on it, a
number or expression text), and every dimension is a named constraint,
`<label>_<what>_<n>`, which FreeCAD shows when the sketch is opened.

| Call | Draws | Dimensions |
| --- | --- | --- |
| `s.rect(w, h, cx, cy, label)` | rectangle centred on (cx, cy) | `_w`, `_h`, centre `_c` |
| `s.rounded_rect(w, h, r, cx, cy, label)` | rectangle with four equal corner radii | `_r`, `_w`, `_h`, `_c` |
| `s.circle(d, cx, cy, label)` | circle | `_d`, `_c` |
| `s.slot(w, h, cx, cy, label)` | horizontal slot, w overall, h wide, round ends | `_h` (diameter), `_w` (centre to centre, w - h), `_c` |
| `s.outline([(x, y), (x, y, r), ...], label)` | closed outline, any corner rounded by r, tangent to both edges | every corner from the origin on a construction polygon, `_p0`...; each radius `_r<i>` |
| `s.polygon([(x, y), ...], label)` | closed outline of straight edges | every vertex from the origin, `_p0`, `_p1`, ... |

Several profiles in one sketch make one feature: two circles pocket two
holes, a rounded rectangle with a smaller one inside pads a frame.
Profiles in one sketch must not cross each other.

How they stay fully constrained, so a custom profile can do the same:

- **Drawn at size.** Geometry is placed where the expressions put it now,
  so the solver starts at the answer and only holds it there. Drawn
  elsewhere, a solver can converge on a flipped or crossed solution that
  satisfies every constraint.
- **Geometric constraints first, then the dimensions** that the geometry
  leaves free: a rectangle is four coincident corners, two horizontal and
  two vertical lines (4 lines x 4 = 16 freedoms, less 8 coincident, less 4
  horizontal or vertical), then width, height and a centre (4 more).
- **A centre is a construction point**, dimensioned from the origin and
  made the midpoint of the profile by a Symmetric constraint. A literal
  zero coordinate (`0`, not an expression that evaluates to zero) puts the
  point on the axis with PointOnObject instead of a zero-length
  dimension, which the solver handles badly.
- **No redundant constraints.** Equal radii on all four arcs plus a radius
  on each is redundant; one radius and three Equals is not. A redundant
  constraint makes the sketch fail to recompute (`Sketch with redundant
  constraints`), not merely warn.

## Custom profiles

For an outline the library does not draw, either:

1. **`s.outline(points, label)`** (or `s.polygon` with no radii), every
   corner an expression pair, `(x, y, r)` to round it. It is always fully
   constrained: the corners are a construction polygon placed from the
   origin, every edge lies on its construction line, and each arc is
   tangent to both its edges with a named radius. Its dimensions are
   coordinates, not lengths: write the points in terms of the design's own
   numbers (`(D.WIDTH / 2, D.HEIGHT - D.CHAMFER)`), so a cell change still
   moves the right thing. Corners may be convex or concave, and the points
   may run either way round. Good for an L with a bend radius, a T, a
   gusset, the half-section of a revolved part:

   ```python
   s.outline([(0, 0, D.OUTER_R), (D.BASE_L, 0), (D.BASE_L, D.THICK),
              (D.THICK, D.THICK, D.INNER_R), (D.THICK, D.UPRIGHT_H),
              (0, D.UPRIGHT_H)], "l")
   ```

   Two radii on one edge must leave some of it straight; one that eats
   the whole edge makes the sketch fail to solve.
2. **Geometry and constraints by hand**, through the low-level calls:

```python
import Part
V = fclib.V
sk = s.sk
L0 = sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(20, 0, 0)))
A0 = sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(20, 5, 0), V(0, 0, 1), 5),
                                     -math.pi / 2, math.pi / 2))
s.c("Tangent", L0, 2, A0, 1)          # end of L0 meets start of A0, tangent
s.c("Horizontal", L0)
s.dim("Radius", A0, expr=D.TAB_R, label="tab_r")
s.dim("DistanceX", L0, 1, L0, 2, expr=D.TAB_L, label="tab_l")
s.place(L0, 1, 0, 0, "tab_origin")    # start of L0 at the origin
s.full("tab")                         # raises with the freedoms left
```

Call `s.full(label)` after each hand-made profile: it raises, naming the
degrees of freedom left or the conflicting and redundant constraints, so
the problem is found at the profile that has it, not at `m.save()`.

Point positions on geometry: 1 the start, 2 the end, 3 the centre (circles
and arcs). Arcs run counter-clockwise from start to end. The sketch's own
axes are geometry -1 (H_Axis, x) and -2 (V_Axis, y); the origin is
(-1, 1).

## Constraint gotchas

- **Signs.** DistanceX and DistanceY between two points are signed: from
  the first point to the second, along +x or +y. Draw the geometry the way
  round the expression implies, or the solver flips it to match.
- **Radius against Diameter.** A full circle takes Diameter (it reads as a
  hole size), an arc Radius.
- **Tangent at an end point** (`Tangent, g1, 2, g2, 1`) joins the two ends
  and makes them tangent: it is one constraint, not a Coincident plus a
  Tangent, which would be redundant.
- **Angles** are radians in `Sketcher.Constraint` and degrees on the
  spreadsheet. `s.dim("Angle", ..., expr=D.DRAFT)` converts the starting
  value; a bare `Sketcher.Constraint("Angle", ..., 30)` is 30 radians.
- **A sketch on a face of the body** (`b.sketch_on`) moves when that face's
  name changes. Prefer base planes with offsets ([PartDesign](partdesign.md#edges-and-faces)).
- **External geometry** (projecting an edge of the body into a sketch) is
  topological naming by another name. Dimension from the origin and the
  spreadsheet instead: the edge's position is already an expression.
