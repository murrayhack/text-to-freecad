---
name: freecad
description: Designs and edits parametric FreeCAD 1.1 parts and assemblies as PartDesign bodies of fully constrained sketches, every dimension driven by a spreadsheet, built headless from Python and checked after each change; exports STEP, STL and 3MF; designs 3D-printed parts for the printer from the first sketch when the project or request says so. Use for FreeCAD models, .FCStd files, sketches, constraints and printable parts. Not for build123d or OpenSCAD models.
license: GPL-3.0-or-later
---

# FreeCAD modelling

A model is a Python build script that writes an `.FCStd`: PartDesign bodies
of fully constrained sketches, padded and pocketed, every dimension a named
constraint whose value is an expression on a **Dims** spreadsheet. Opened in
FreeCAD, it is an ordinary parametric model: change a cell, recompute, and
everything follows. The script is the source; the `.FCStd` is rebuilt from
it, and checks run on what it builds.

## Start with the task

| Task | Start with | Reference |
| --- | --- | --- |
| **A new part or project** | `python3 <skill>/scripts/new_project.py DIR --name NAME [--print [PRINTER]] [--material M] [--slicer PROJECT.3mf]` (the model is `DIR/NAME.FCStd`), then replace the example in `dims.py` and `build.py` | [Sketches](references/sketches.md), [PartDesign](references/partdesign.md) |
| **Parts that fit together: a lid, a bushing on a shaft, a board in a case** | Each part a body, modelled where it sits in use; the fit measured in `check.py` | [PartDesign](references/partdesign.md#parts-that-fit-together), [Checks](references/checks.md#design-intent) |
| **Edit a model built this way** | `dims.py` for a number, `build.py` for a feature, then `sh make.sh` | [Parameters](references/parameters.md) |
| **A 3D-printed part** | `freecad-project.toml`'s `[print]` table, read *before* the first sketch | [3D printing](references/3d-printing.md) |
| **A hole over a cavity, a horizontal hole, a nut trap, a split** | `Body.floating_hole` (hole-in-hole), `Sketch.teardrop`; each can be turned off in `[features]` | [Printable features](references/printable-features.md) |
| **A heat-set insert** | `fclib.insert_rows("M3", near=__file__)` in `dims.py`, `Body.insert_hole` in `build.py`; the person's own inserts in `[inserts]` | [Printable features](references/printable-features.md#heat-set-inserts) |
| **Slice it with the person's printer profile** | Their OrcaSlicer project: `new_project.py DIR --slicer PROJECT.3mf`, then `slice_check.py` (make.sh runs it) | [3D printing](references/3d-printing.md#slice-it) |
| **A profile no library call draws** | `Sketch.outline` (corners with radii), or geometry plus `c()`, `dim()` and `full()` | [Sketches](references/sketches.md#custom-profiles) |
| **Check a model, any `.FCStd`** | `sh <tools>/run.sh <tools>/check_model.py model.FCStd` | [Checks](references/checks.md) |
| **Check what the model is for** | The project's `check.py` | [Checks](references/checks.md#design-intent) |
| **See it** | `sh <tools>/run.sh --gui <tools>/snapshot.py model.FCStd out.png --view iso,top` | [Checks](references/checks.md#pictures) |
| **Export STEP, STL, 3MF** | `sh <tools>/run.sh <tools>/export.py model.FCStd out --formats step,stl,3mf` | [Export](references/export.md) |
| **A model built by the project's own scripts, not fclib** | Keep its pipeline. After every build also run `check_model.py` on each model it writes, and `print_check.py` on each printed part that changed; offer once to add a `freecad-project.toml` and to call both from its `make.sh` | [Checks](references/checks.md#a-project-with-its-own-pipeline) |
| **An existing `.FCStd` not built by a script** | Open it, report what `check_model.py` says, and ask before rebuilding it as a script | [Parameters](references/parameters.md#a-model-made-in-the-window) |
| **Electronics, vendor parts, assemblies** | Part primitives or an imported STEP beside the bodies, in groups | [PartDesign](references/partdesign.md#parts-that-are-not-printed) |

**Once per project, keep this skill in use.** A summary of a long session
drops this file, and a part changed after that goes unchecked. The first
time this skill works on a project, look in its agent guidance
(`AGENTS.md`, else `CLAUDE.md`) for a line naming text-to-freecad; if there
is none, add one and tell the person:

```markdown
- **CAD:** use the text-to-freecad skill for every change to the FreeCAD
  models, and load it again after a context reset. Run its `check_model.py`
  and, for printed parts, `print_check.py` before handing parts over.
```

`<skill>` is this skill's folder. `<tools>` is a project's `fctools/` (the
scripts, copied in by `new_project.py`) or `<skill>/scripts`.

## Setup

FreeCAD 1.1 or later. `scripts/run.sh` finds it: on macOS in
`/Applications/FreeCAD.app`, elsewhere `freecadcmd` on the PATH, or the
`FREECADCMD` and `FREECAD` variables. Check it once:

```bash
sh <tools>/run.sh <tools>/check_model.py --help
```

Run every FreeCAD script through `run.sh`, never `freecadcmd script.py`
directly: freecadcmd opens each extra argument as a file, and a script that
raises still exits 0, so a failed build would look like a success. `run.sh`
passes the arguments through, exits with the script's status (an exception
exits 1), and strips freecadcmd's carriage returns and banners. `--gui` runs
the script in FreeCAD's window, for pictures and colours: the window opens
and closes by itself (a second or two on the person's screen).

## Write a model and build it

`new_project.py` lays out a project the way the rest of this skill assumes:

```text
cad/
  dims.py                 ROWS: (alias, value or "=formula", note), the one source of numbers
  build.py                writes NAME.FCStd with fclib
  check.py                this model's design intent, measured
  make.sh                 build -> check_model -> check.py -> print_check -> export -> slice_check
  freecad-project.toml    how the parts are made (with --print or --slicer)
  slicer/                 the person's OrcaSlicer project, their printer profile (with --slicer)
  fctools/                fclib.py, run.sh and the check, export, slice and snapshot scripts
```

A build script, with `fclib` (its docstring has the planes' frames):

```python
import fclib
from fclib import D
import dims

m = fclib.Model("bracket.FCStd", dims.ROWS)
b = m.body("bracket")
s = b.sketch("outline", "XY")
s.rounded_rect(D.WIDTH, D.DEPTH, D.CORNER_R, 0, 0, "outline")
b.pad("plate", s, D.THICK)
s = b.sketch("holes", "XY", offset=D.THICK)
s.circle(D.HOLE_D, D.HOLE_DX, 0, "right")
s.circle(D.HOLE_D, -D.HOLE_DX, 0, "left")
b.pocket("holes", s, through_all=True)
b.chamfer("top_edge", D.CHAMFER, fclib.edges_at("z", m.ev(D.THICK)))
m.save()
```

```text
$ sh make.sh
wrote /work/cad/bracket.FCStd
PASS recompute - 14 objects
PASS sketches - 2 sketches, all fully constrained
PASS body bracket - 1 solid(s), valid True, closed True, volume 9399.8 mm3, 60.00 x 40.00 x 4.00 mm
PASS driven - 15 of 15 sketch dimensions driven, and every feature size
PASS
...
```

- **`D.NAME` is an expression, not a number.** `D.WIDTH / 2 - D.WALL` builds
  the text `((Dims.WIDTH / 2.0) - Dims.WALL)`; the model stores it, so the
  sketch follows the spreadsheet. Never pass `m.ev(...)`'s float where a
  dimension goes: the constraint would be a plain number the sheet cannot
  move.
- **Every number belongs in `dims.py`**, with a note saying where it came
  from: a datasheet, a measurement, the person, or ASSUMED. A number not on
  the sheet is a dimension nobody can change in FreeCAD.
- **`m.save()` refuses** a model in which any sketch is not fully
  constrained, has a conflicting, redundant or malformed constraint, or any
  feature fails: it prints each problem and writes nothing.
- **A body is one solid.** FreeCAD lets a pad touching nothing add a second
  solid without complaint. `m.save()` counts each finished body's solids
  and refuses a piece standing apart (or a pocket cutting the part in two),
  with each piece's volume and place. Pieces may stand apart while the
  part is built (feet before the plate that joins them). A part meant to
  be several pieces says how many: `m.body("straps", solids=2)`.
- **Build on base planes with offsets** (`b.sketch("rim", "XY",
  offset=D.THICK)`), not on faces: a face's name changes when an earlier
  feature does (the topological naming problem).
- **Put radii in the sketch** (`s.outline` takes a radius per corner), and
  use fillet and chamfer features only where a sketch cannot reach. A
  fillet stores its edges by name; a resize in FreeCAD that renumbers them
  breaks it ("Invalid edge link"), though the build that made it passed.
  Every dress-up feature gets a resize test in `check.py`
  ([PartDesign](references/partdesign.md#edges-and-faces)).
- **The script overwrites the `.FCStd`.** A change made only in FreeCAD's
  window is lost at the next build unless it goes into `dims.py` or
  `build.py` too. Say so when handing a model over.
- Units are millimetres and degrees. Frame: X right, Y back, Z up; a
  printed part's orientation on the bed is separate (`[parts.NAME] up`).
- A missing or conflicting dimension that changes the result is the
  person's to settle; a value chosen in its place is an assumption, marked
  ASSUMED in its note and listed at the hand-off.

## Check each change

After every build, read what it printed: a contradiction with what you
intended is fixed before anything else. Then check the change the way it
can be checked:

| The change | Check it with |
| --- | --- |
| Any change | `make.sh`, or `check_model.py`: recompute, every sketch at 0 degrees of freedom with no conflicting or redundant constraint, every body one valid closed solid (or the pieces it declares), every dimension driven |
| A number the person gave: a size, a distance, a hole | An assertion in `check.py` on what the geometry measures (`BoundBox`, `Volume`, `distToShape`, a probe), never by restating the constant |
| Parametric intent: "the holes follow the width" | `fclib.set_cells(doc, WIDTH=80)` in `check.py`, then measure again; or `check_model.py --resize WIDTH=80` for recompute alone |
| Parts that fit together, an assembly | `fclib.overlaps({...})` for interference; `fclib.gap(a, b)` for a clearance; `fclib.sweep(...)` for a part's path in or a mechanism's travel |
| A printed part | `print_check.py` with the project's profile: fits the bed volume, contact with the bed, overhangs, bridges, thin walls ([3D printing](references/3d-printing.md#check-it)) |
| A printed part, as the slicer sees it | `slice_check.py` with the person's OrcaSlicer profile: the profile agrees with `[print]`, anything starting in mid-air, overhang walls, bridges, support, time and filament ([3D printing](references/3d-printing.md#slice-it)) |
| New features, placements, appearance | `snapshot.py`, from the angle that shows the change |

- **A failed recompute keeps the last good shape.** An object in `Invalid`
  state still has a `Shape`: the previous build's. Never measure a model
  whose recompute failed; `fclib.open_model` refuses one.
- A number is never read off a picture: a snapshot shows arrangement and
  appearance, not dimensions.
- A check is trusted once it has been seen to fail: plant what it guards
  against (a hole moved into a wall, a part 0.5 mm too wide) and watch it
  report it, then remove the plant.
- A check that fails or cannot decide has shown nothing about the design.
  Never claim a fit, a clearance or an assembly sequence works without a
  check that measured it: say it is unchecked instead.
- A retry that leaves out or shrinks a specified feature (a fillet
  skipped, a radius reduced) builds a different design: say so instead.

## Design for 3D printing

A part is designed for printing when the request says it is printed (3D
print, FDM, a printer, a filament or a slicer named), or the project's
`freecad-project.toml` has a `[print]` table. Look for that file, from the
model's folder upwards, before the first sketch of any part. Otherwise
build what was asked: no draft, no chamfers on the bed edge, no hole
compensation, no orientation; say which process the design suits if one is
evident.

When it is printed:

1. **Before the first sketch**, read [3D printing](references/3d-printing.md)
   and the profile: walls at least `min_wall_mm`, overhangs within
   `max_overhang_deg` (a 45 degree chamfer or a tapered pocket instead of a
   flat ceiling), the bed face flat, holes and fits from the profile's
   clearances. **Every feature stands on its own part's material, as
   printed**: a lip, rim, tongue, hook or boss added for a fit is placed
   relative to the mating part, and can land just off its own part, over a
   hollow (see [Parts that fit together](references/partdesign.md#parts-that-fit-together)).
   Set the profile from what the person said (printer,
   material, build volume) and copy the clearances the design uses onto
   the Dims sheet. Model each part as it sits in use; decide how it lies
   on the bed and record that as `[parts.<body label>] up = "-z"`:
   `print_check.py` and `export.py --laid-out` turn it.
2. **The person's slicer profile.** Ask which printer, process and filament
   they slice with, and for an OrcaSlicer project (`.3mf`) saved with those
   selected (one they already printed from will do). Never pick a profile
   for them, from a printer's name or from Orca's own list. Show what it
   holds (`slice_check.py --show PROJECT.3mf`), confirm it with them, then
   `new_project.py DIR --slicer PROJECT.3mf [--filament N]`: the `[print]`
   table must agree with it, or `slice_check.py` fails. Without OrcaSlicer
   or a project, say the parts were not sliced.
3. **After every build**, `print_check.py`, then after the export
   `slice_check.py` (make.sh runs both). A `FAILED` result is fixed before
   anything else; a warning is fixed when the fix leaves what was asked
   for as it was, else reported with its number. `NOT CHECKED` (exit 3) is
   no pass.
4. **At the hand-off**, say the printer, process and material the checks
   judged with, each part's orientation, the warnings left, and the time
   and filament the slicer gave. Give the 3MF to slice (or
   `out/SLICE/<part>.3mf`, the part in their profile), not the STEP: a
   slicer meshes a STEP with its own importer, unchecked.

## Hand off

The reply is the person's record of the work: the models made or changed,
the files written, the checks run and what they showed, the requirements
no check covered, every value marked ASSUMED, and every departure from the
request. Give the `.FCStd` path, and say that changes made only in
FreeCAD's window are lost on the next build unless they go into `dims.py`.
A file exported is a path, not a picture.

If the project keeps a decision log (a `DECISIONS.md`, a `TASKS.md`), add
the change to it in the same piece of work.
