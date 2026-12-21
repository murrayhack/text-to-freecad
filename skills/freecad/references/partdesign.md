# PartDesign

Each part that is made (printed, machined, cut) is one `PartDesign::Body`:
a chain of features, each adding to or cutting from the one before, ending
in one solid. `check_model.py` fails a body that is several solids or none.

## Planes and frames

`b.sketch(label, plane, offset)` attaches to one of the body's base planes
and moves it `offset` (an expression) along its normal. In FreeCAD 1.x:

| Plane | Sketch x | Sketch y | Normal | Offset moves it to |
| --- | --- | --- | --- | --- |
| `"XY"` | X | Y | +Z | z = +offset |
| `"XZ"` | X | Z | **-Y** | y = **-offset** |
| `"YZ"` | Y | Z | +X | x = +offset |

The XZ plane faces -Y: a sketch on it looks at the model from the front
(-Y towards +Y), so its x is X and its y is Z, and a positive offset moves
it towards the viewer, to negative Y. To put an XZ sketch at y = 10, offset
it by `-10` (`-D.DEPTH`). Measured on FreeCAD 1.1; a script from another
version may put XZ sketches on the other side, so check one bounding box
after the first build.

## Features

| Call | Does |
| --- | --- |
| `b.pad(label, s, length, reversed=False, taper=None, midplane=False)` | extrudes along the sketch's normal; `midplane` both ways |
| `b.pocket(label, s, length=None, reversed=False, taper=None, midplane=False, through_all=False)` | cuts against the normal |
| `b.revolve(label, s, angle=360, axis="V_Axis", groove=False)` | turns a profile about the sketch's y axis (`H_Axis`: x); `groove` cuts |
| `b.fillet(label, radius, pick)` / `b.chamfer(label, size, pick)` | rounds or chamfers the edges of the body as it stands that `pick` accepts |
| `b.mirror(label, [features], plane="YZ")` | mirrors features across a base plane |

Lengths, angles and sizes are expressions, stored on the feature, so a cell
change moves them. FreeCAD 1.1 replaced `Midplane` with `SideType`
("One side", "Two sides", "Symmetric"); fclib sets the new property.

- **Pad and pocket directions.** A pad grows along the normal, a pocket cuts
  against it, so a pocket sketched on the body's top face (`"XY"`,
  `offset=D.THICK`) cuts down into it. `reversed=True` flips either. When a
  pocket "does nothing", it is usually cutting into air on the other side.
- **Taper.** A negative taper narrows a pad as it grows, or a pocket as it
  goes in. `pocket(..., taper=-45)` cuts a 45 degree countersink, a chamfered
  window or a printable sloped ceiling in one feature, where a chamfer
  feature on a broken edge fails.
- **Through all** cuts however thick the body becomes: use it for holes
  that go through, so a thicker part keeps its holes open.
- **Revolve's profile** lies on one side of its axis and may touch it, never
  cross it. Sketch a turned part's half-section with `s.outline` on the
  `"XZ"` plane (sketch x is the radius, sketch y is Z), and revolve about
  `V_Axis`, which becomes the model's Z axis. A chamfer or a radius goes in
  the half-section. A flanged bushing, flange at the bottom:

  ```python
  s = b.sketch("section", "XZ")
  s.outline([(D.BORE_D / 2, 0), (D.FLANGE_D / 2 - D.CHAMFER, 0),
             (D.FLANGE_D / 2, D.CHAMFER), (D.FLANGE_D / 2, D.FLANGE_T),
             (D.BODY_D / 2, D.FLANGE_T), (D.BODY_D / 2, D.FLANGE_T + D.BODY_L),
             (D.BORE_D / 2, D.FLANGE_T + D.BODY_L)], "section")
  b.revolve("bushing", s)
  ```

## Edges and faces

FreeCAD names faces and edges by number (`Face6`, `Edge12`), and an earlier
feature's change can renumber them: a fillet then lands on the wrong edge,
or a sketch on the wrong face. FreeCAD 1.0's topological naming work helps
but does not remove it. So:

- **Sketch on base planes with offsets**, not on faces. The offset is an
  expression, so the sketch moves with the spreadsheet.
- **Pick edges by geometry, at build time**: `fclib.edges_at("z", value)`
  (edges lying wholly at a height), `fclib.edges_along("z")` (straight edges
  parallel to an axis), or any function of a `Part.Edge`. The build picks
  them by position each time and stores their names; the next rebuild picks
  again. A pick that chooses nothing raises.
- A rounded rectangle's vertical sides meet its corner arcs at seam edges:
  `edges_along("z")` picks those too. Pick by position or curve type
  instead (`isinstance(e.Curve, Part.Line)` and its x, y).
- **Radii and chamfers in the sketch first.** A dress-up feature (fillet,
  chamfer) stores its edges by name, and a change in FreeCAD that adds or
  removes edges renumbers them: the feature fails with `Invalid edge link`,
  though the build that made it passed. In the L-bracket example an
  inside-corner fillet failed as soon as the bracket was widened; the same
  radius drawn in the section (`s.outline`) survives every resize. A 45
  degree chamfer round an opening is a tapered pocket (`taper=-45`).
- **When a dress-up feature is needed**, add it last, after the pads and
  pockets that would renumber its edges, and give it a resize test in
  `check.py` (`fclib.set_cells`, then measure): that test is what finds a
  broken edge link.
- A fillet radius larger than its neighbouring faces allow fails the
  feature. The build refuses the model; reduce the radius or fillet
  fewer edges, and report it.
- Booleans fail on slivers: a wall or a flat thinner than about 0.1-0.2 mm
  left between two features can break a later feature. Leave a real flat
  (0.2 mm or more) or remove the sliver.

## Parts that fit together

Model each part where it sits in use, in the same frame, each its own
body: a lid on its box, a bushing on its shaft, a board in its case. Then
the fit is measured on the geometry as it is, and a resize moves every
part together.

- **Place a part by its sketches' offsets**, expressions on the sheet: the
  lid's lip sketch at `offset=D.BOX_H - D.LIP_H`, its plate at
  `offset=D.BOX_H`. Pad what touches the rest of the body first (the lip),
  then what sits on it.
- **Every feature stands on its own part, as printed.** A lip, rim, tongue,
  hook or boss is placed relative to the *mating* part (0.15 mm inside the
  shell's walls), so it can land just off its own: inside the lid's wall,
  over the lid's hollow, standing on nothing. Where a feature is inset from
  the mating part's cavity, shrink its own part's cavity to match: anything
  in the hollow has to pass the feature's opening anyway. fclib's one-solid
  rule fails the build when the feature touches nothing at all; a feature
  touching only by an edge, or by a sliver, still needs a look at its
  section as printed.
- **The fit is a number on the sheet**: `("LIP_CLEAR", 0.1, "friction fit,
  per side; tune by a test print")`, and the mating part is drawn from it
  (`D.OPEN_W - 2 * D.LIP_CLEAR`). Never draw both parts to the same nominal
  size and hope the printer makes room.
- **Printing turns each part separately** (`[parts.lid] up = "-z"`): model
  for use, print as the profile says.
- Check it in `check.py`: no interference (`fclib.overlaps`), the
  clearance where it matters (`fclib.gap` on the zone, not the whole part:
  a lid resting on its rim touches it, gap 0, while its lip has 0.1 mm), and
  the way it comes apart (`fclib.sweep` along the removal direction)
  ([Checks](checks.md#design-intent)).

## Parts that are not printed

Electronics, fasteners and vendor parts sit beside the bodies to check fits
against, not to be made:

- **Part primitives** (`Part::Box`, `Part::Cylinder`) with their sizes and
  placement as expressions on the same spreadsheet: `doc.addObject("Part::Box",
  "pcb")`, then `setExpression("Length", "Dims.PCB_L")` and
  `setExpression(".Placement.Base.x", ...)`. They stay parametric.
- **An imported STEP** (`import Import; Import.insert(path, doc.Name)`) is
  fixed geometry: place it with expressions on its Placement.
- Group them (`m.group("Electronics", [...])`) apart from the made parts
  (`m.group("Case", [...])`), so checks and exports can tell them apart.
- `fclib.finished(doc)` lists what a person looks at: every body, and every
  shape nothing else is built from.

FreeCAD 1.1's Assembly workbench (joints, solving) is not used here:
parts are placed by expressions on the spreadsheet, so a resize moves them
with everything else, and `check.py` measures the fits.
