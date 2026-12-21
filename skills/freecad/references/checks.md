# Checks

Two kinds, never confused:

- **What every model owes**: `check_model.py`, on any `.FCStd`.
- **What this model is for**: the project's `check.py`, written for the
  request: its sizes, its fits, its clearances, its resize behaviour.

And for printed parts, `print_check.py` ([3D printing](3d-printing.md#check-it)).

## check_model.py

```text
$ sh fctools/run.sh fctools/check_model.py plate.FCStd --resize WIDTH=60
model: plate.FCStd
PASS recompute - 37 objects
PASS sketches - 4 sketches, all fully constrained
PASS body plate - 1 solid(s), valid True, closed True, volume 2908.5 mm3, 40.00 x 20.00 x 4.00 mm
WARN driven - 9 of 15 sketch dimensions driven; plain numbers: sq:sq_w_1, ...
resize: WIDTH 40 -> 60
PASS recompute (resized) - 37 objects
...
PASS
```

| Line | Means |
| --- | --- |
| `recompute` | an object is `Invalid` or in `Error`: a sketch that does not solve, a feature that fails |
| `sketch <label>` | its degrees of freedom left, or its conflicting, redundant, partially redundant or malformed constraints, by number |
| `body <label>` | not one valid closed solid (or not the pieces `m.body(name, solids=N)` declared): a pad that does not touch the body makes two, and the line lists each piece's volume and place |
| `driven` (WARN) | dimensions that are plain numbers, not expressions on a spreadsheet: they cannot be changed from the sheet |
| `resize` | with `--resize ALIAS=VALUE`, the same checks after setting the cells (not saved) |

The last line is `PASS` alone only when nothing failed; exit 0 pass, 1 fail,
3 not checked (the file did not open). `--json out.json` writes the results.

A failed recompute leaves every object's last good shape in place: the
`body` lines after a failed `recompute` describe the previous build. Fix the
recompute first.

## Design intent

`check.py` opens the model, measures the geometry and states each result:

```python
import fclib

c = fclib.Checks()
doc, v = fclib.open_model("case.FCStd")     # refuses a failed recompute
shell = doc.getObject("front_shell").Shape
bb = shell.BoundBox
c("body size", abs(bb.XLength - v("WIDTH")) < 0.01,
  f"{bb.XLength:.2f} wide, WIDTH {v('WIDTH')}")
c.done()                                     # PASS alone, or "n FAIL"; exit code
```

Compare with a tolerance (`abs(x - want) < 1e-3`): the kernel's numbers
carry rounding (`ZMin` of `-0.0000`). Measure the geometry; never restate
the constant (`v("WIDTH") == 78` checks
the spreadsheet, not the part). Tools, on `Part.Shape`:

| Question | Measure |
| --- | --- |
| Overall size | `shape.BoundBox` (`XLength`, `ZMin`...); `optimalBoundingBox()` for a tight one |
| Is there material here, or a hole | `shape.isInside(V(x, y, z), 1e-6, True)` at a probe point |
| Is a hole clear | a cylinder a hair smaller than the hole: `pin.common(shape).Volume < 1e-6` |
| Is a wall whole round an insert | the ring that should be solid: `ring.cut(shape).Volume < 1e-3` |
| Clearance between parts | `fclib.gap(a, b)` (0 when touching or overlapping) |
| Clearance in one place, where the parts also touch elsewhere | the gap of that zone: `fclib.gap(lid.common(Part.makeBox(...)), box)`, the box enclosing just the lip |
| Interference in an assembly | `fclib.overlaps({"lid": lid, "pcb": pcb, ...})`: every pair sharing volume, exact |
| Can a part come out (or go in) that way | `fclib.sweep(part, fixed, V(0, 0, 1), 20)`: the worst overlap as the part moves from where it is modelled, 20 mm along the direction. A part modelled in place is swept the way it comes out; anything above 0 at the start is interference as modelled |
| Size of an assembly | `a.fuse(b).BoundBox`, or the boxes' extremes |
| A section | `shape.slice(V(0, 1, 0), y)`: wires at a plane, to measure an opening |
| Does it survive a resize | `fclib.set_cells(doc, WIDTH=83)`, then measure again |

- **A check is trusted once it has been seen to fail.** Plant what it
  guards against (move a hole into a wall, make the board 1 mm wider) and
  watch it fail, then remove the plant. A check that has never failed may
  be measuring nothing: a probe in the wrong place, a volume of a shape
  that does not exist.
- **A probe that finds material does not show it is attached.** "The lip
  is there all round" measured with `isInside` passes on a ring floating
  over a hollow. A check that a feature exists also checks it is joined:
  the body is one solid (`len(shape.Solids) == 1`), or a probe 0.1 mm into
  the material it stands on, in the print orientation, is inside.
- **Insertion and travel are paths, not end positions.** Two parts can fit
  where they end up and still collide on the way in; step the part along
  its path (`sweep`) and check every step.
- **Resize tests are design intent too.** "The holes follow the width" is
  checked by changing the width and measuring the holes.
- **Report what a check does not see**: the poses not taken, a path checked
  only at its ends, a fit judged on nominal sizes with no print tolerance.

## A project with its own pipeline

A project whose models are built by its own scripts (its own sketch
library, `check.py` and `make.sh`) keeps them. Its checks were written for
its fits; nothing in them says each printed part is one solid, standing on
the bed. So after every build, run this skill's checks on what it wrote:

```bash
sh <tools>/run.sh <tools>/check_model.py cad/case.FCStd
sh <tools>/run.sh <tools>/print_check.py cad/case.FCStd --part back_lid --up=-y
```

`check_model.py` reads any `.FCStd`; `print_check.py` needs a
`freecad-project.toml` with a `[print]` table, found from the model upwards.
Offer once to add one (from the person's slicer project, as for a new
project) and to call both checks from the project's `make.sh`, so they run
without anyone remembering them. A body meant to be several pieces carries
an integer property `Solids` with the count (what `m.body(name,
solids=N)` sets); without it, the checks expect one.

## Pictures

```bash
sh fctools/run.sh --gui fctools/snapshot.py case.FCStd tmp/case.png --view iso,front --size 1200x900
sh fctools/run.sh --gui fctools/snapshot.py case.FCStd tmp/lid.png --show back_lid --style wireframe
```

`--view` takes `iso`, `front`, `back`, `top`, `bottom`, `left`, `right`, or
several separated by commas (one file each, `_<view>` added to the name;
one view writes the name as given). Folders are made as needed. A picture
with nothing in it is an error, not a blank file. `--show` draws
only those objects (by Name or Label), `--hide` leaves some out. FreeCAD's
window opens for a second or two and closes. Read the PNG to look at it.

A picture shows arrangement and appearance: what is where, whether a
feature exists, which way it faces. It never shows a dimension: measure in
a check. Look at the change from the angle that shows it, a part on its own
before the assembly, and the back as well as the front.

`run.sh --gui` closes the window even when the script fails, and prints the
traceback. If it ever hangs, a FreeCAD window is waiting on something:
kill that process (only the one `run.sh` started).
