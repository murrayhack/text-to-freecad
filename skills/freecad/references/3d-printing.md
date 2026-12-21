# 3D printing (FDM)

Read this before the first sketch of a part that will be printed. The
numbers here are general FDM practice for a 0.4 mm nozzle; the project's
`freecad-project.toml` overrides them, and what the person knows of their
own printer overrides both.

## The profile

```toml
[print]
process = "fdm"
printer = "Bambu Lab P1S"
nozzle = 0.4                    # mm
layer_height = 0.2              # mm
material = "PLA"
build_volume = [256, 256, 256]  # mm, X Y Z
max_overhang_deg = 45           # from vertical, printed without support
max_bridge_mm = 10              # a flat ceiling this wide bridges
supports = false                # false: design so no part needs them
# min_wall_mm = 0.8             # default: two lines, 2 x nozzle
clearance_mm = 0.2              # a sliding fit between two printed parts, per side
press_fit_mm = 0.05             # interference for a press fit, per side
hole_compensation_mm = 0.15     # a printed vertical hole comes out this much
                                # smaller in diameter: drawn this much larger

[parts.bracket]
up = "+z"                       # which of the part's own axes faces up on the bed
# supports = true               # this part alone printed on supports
```

`print_check.py` and `export.py --laid-out` read it, found from the model's
folder upwards; `slice_check.py` also reads its `[slicer]` table
([Slice it](#slice-it)), and fclib's printing helpers its `[features]`
table, each feature on unless set false
([Printable features](printable-features.md)). Put the clearances the build uses on the Dims sheet too
(`("FIT_CLEAR", 0.2, "freecad-project.toml clearance_mm")`), so a sketch can
use them as expressions.

## Design it

Decide how the part lies on the bed first: it decides which faces are
overhangs, which way the layers run, and where the part is weak.

- **Model in use, print as laid out.** Draw the part the way it sits in
  use, and say how it lies on the bed in `[parts.<body label>] up` (the
  body's Label; `"-z"` turns it upside down). `print_check.py` and
  `export.py --laid-out` turn it; the model stays as it is used.
- **Orientation.** Put the largest flat face on the bed. Layers bond
  weaker than the plastic along them: a part that bends (a clip, a hook, a
  bracket's arm) is laid so the bending stress runs along the layers, not
  across them. A cosmetic face goes up or to a side, not on the bed.
  Record it: `[parts.<label>] up = "..."`. `print_check.py --candidates`
  ranks the six axis orientations by overhang and bed contact.
- **A part printed on supports** says so in its own entry,
  `[parts.<label>] supports = true`, when the person prints it that way
  (a small cap's flange, a part with a floor over the bed). Its overhangs
  then warn instead of failing, and `slice_check.py` slices it with
  support on for that part alone, as a person sets it on one object in
  OrcaSlicer; the other parts stay without. Design for no supports first:
  this records how a part is printed, not a way past the check.
- **Walls** at least `min_wall_mm` (two lines, 0.8 mm), better three or
  four lines (1.2-1.6 mm) for anything that takes a load. A wall thinner
  than one line (0.45 mm) does not print. Make wall thicknesses multiples
  of the line width where it matters, so the slicer does not leave gaps.
- **Overhangs.** A downward face steeper than `max_overhang_deg` from
  vertical needs support. Instead: a 45 degree chamfer where a flat ceiling
  would be (`pocket(..., taper=-45)`, or a chamfer feature), a teardrop on
  a horizontal hole (`Sketch.teardrop`), a slope under a ledge. A flat
  ceiling up to `max_bridge_mm` wide bridges; a hole that starts on one
  (a counterbore or nut pocket printed face-down) is `Body.floating_hole`
  ([Printable features](printable-features.md)). Nut traps, magnets,
  splits, dovetails and corner reliefs are there too.
- **The bed edge.** Chamfer the edges on the bed (0.4-0.6 mm, 45 degrees)
  rather than fillet them: a fillet there is an overhang that starts at the
  first layer, and a chamfer also hides the first layer's squash (elephant
  foot). Fillets are fine on the top and on vertical edges.
- **Holes.** Vertical holes print smaller than drawn: add
  `hole_compensation_mm` to the diameter. Horizontal holes print slightly
  oval with a sagging top; for a precise one, drill or ream it, or make it
  vertical. Screws: M3 clearance 3.4 mm, M3 tapped into plastic 2.5-2.8 mm,
  M2.5 clearance 2.9 mm, plus compensation.
- **Heat-set inserts.** `fclib.insert_rows` puts the insert's hole,
  depth, wall and boss on the sheet from a table of common inserts, and
  `Body.insert_hole` cuts them ([Printable features](printable-features.md#heat-set-inserts)).
  Ask which inserts the person has; the table's figures stay ASSUMED until
  the insert's datasheet or a test print.
- **Fits between printed parts.** Sliding: `clearance_mm` per side (0.2 mm;
  0.3 mm for a loose fit, 0.15 mm for a snug one). A lid held by friction
  but taken off by hand: 0.1-0.15 mm per side. Press: `press_fit_mm` of
  interference. A pin that rotates in a hole: 0.25-0.3 mm per side. Print a
  small test piece for any fit that matters, and say so.
- **A bought part in a printed hole** (a steel shaft, a bearing, a magnet):
  draw the hole at the part's size, plus the fit's clearance on each side,
  plus `hole_compensation_mm` if the hole is vertical as printed (it
  shrinks; the clearance is what remains). Note both terms on the sheet.
- The profile's clearances are what the checks and the person read; the
  build reads the Dims sheet. Copy each one the design uses onto the sheet,
  with the profile named in its note.
- **Snap fits and clips.** Bending strain kept under about 2-3% for PLA
  (more for PETG); the arm lies along the layers. Check the arm's
  deflection against its length and thickness in `check.py` if it matters.
- **Small details.** Text and features smaller than the nozzle (0.4 mm) do
  not print; embossed text at least 0.6 mm tall in relief and 5-6 mm high.
- **Large flat parts** warp (ABS, ASA most, PLA least): a brim, rounded
  corners, ribs instead of a thick plate.

## Check it

```bash
sh fctools/run.sh fctools/print_check.py bracket.FCStd
sh fctools/run.sh fctools/print_check.py bracket.FCStd --part bracket --up bracket=-z
sh fctools/run.sh fctools/print_check.py bracket.FCStd --part bracket --candidates
```

```text
profile: /work/cad/freecad-project.toml (Bambu Lab P1S, 0.4 mm nozzle, PLA)
tee: printed with its +z up
PASS tee: fits - 40.0 x 20.0 x 25.0 mm in 256 x 256 x 256
PASS tee: bed - 200 mm2 on the bed
FAIL tee: overhang Face6 - ceiling, 300.0 mm2 at z 20.0 (centre [-12.5, 0.0, 20.0])
WARN tee: overhang Face7 - small hole, 46.37 mm2 at z 7.0 (centre [0.0, 0.0, 10.0])
FAIL tee: overhang Face8 - ceiling, 300.0 mm2 at z 20.0 (centre [12.5, 0.0, 20.0])
PASS tee: walls - no sampled wall under 0.8 mm
FAILED: 2 error(s), 1 warning(s)
```

Each part is turned as its `up` says and lowered onto the bed, then:

| Line | Means |
| --- | --- |
| `fits` | its box on the bed inside `build_volume` |
| `bed` | area flat on the bed: none fails (it stands on an edge or a point), under 10% of its footprint warns (a brim, or another orientation) |
| `pieces` | a part declared as several pieces (`m.body(name, solids=N)`): each must start on the bed. One that starts higher prints in the air, and the line gives its volume and place |
| `solids` | a body that is not the one solid (or the pieces) it should be: each piece's volume and place on the bed, and whether it touches anything. Then `NOT CHECKED` |
| `overhang FaceN` | a downward face steeper than `max_overhang_deg`, not on the bed: an `overhang`, a `ceiling` (flat, over an opening wider than `max_bridge_mm`), a `horizontal round` (a hole wider than 8 mm; a convex round, a fillet on a bottom edge, is an `overhang`); an error with `supports = false`, a warning with `supports = true`. A `bridge` (flat, narrower), a `small hole` (horizontal, up to 8 mm) and a `ledge` warn. A ledge is an overhang, however steep, that sticks out no further than `max_ledge_mm` (default 2 line widths, 0.9 mm for a 0.4 nozzle) past the part under it: a hook's groove, a small fillet on the bed edge. It is held along the wall it comes out of and prints as drawn; a bridge with a hole starting on it says so. Hole-in-hole steps are counted in the `overhangs` line, not warned |
| `wall FaceN` | sampled thickness under `min_wall_mm` (warning) or under one line, nozzle x 1.125 (error), with the thinnest place found |
| `skin FaceN` | a flat skin, measured up through it (the bottom of a blind hole, a floor), under `min_wall_mm`: it prints in layers, so under one layer is an error and otherwise a warning, with its layer count. A sacrificial membrane, when `[features]` makes them, is named in the `walls` line instead |

The last line leads with the state: `OK` (exit 0; warnings may remain),
`FAILED` (exit 1), `NOT CHECKED` (exit 3: no profile, a part that did not
recompute, a body that is not one solid). `NOT CHECKED` is never a pass.
`--json out.json` writes every number: the overhangs' faces, areas and
positions; the thin samples' thickness and place.

What it does not check, to say at the hand-off: whether a bridge has
something to bridge between, fits between parts (that is `check.py`'s, with
the profile's clearances), strength across the layers, the slicer's own
behaviour (seams, supports it adds, first-layer squash), and walls thinner
than the sampling found (it samples, a sharp thin fin can fall between
samples). Face numbers change when the model does: match findings by
position (`centre`), not by number, across builds.

## Slice it

`print_check.py` judges the CAD geometry. `slice_check.py` slices the
exported parts in OrcaSlicer, with the person's own printer, process and
filament, and reports what the slicer makes of them.

**The profile is the person's, never a guess.** Ask which printer,
process and filament they slice with, and for an OrcaSlicer project saved
with those selected (File > Save project as; any model on the plate, or a
project they already printed from). OrcaSlicer's own profiles are packed
inside the app, and a person's presets inherit from them, so the project
is the one place the full, resolved settings are written down. See what
it holds, and confirm it with the person:

```bash
sh fctools/run.sh fctools/slice_check.py --show ~/Downloads/vorbot.3mf
```

```text
vorbot.3mf, saved by OrcaSlicer 2.4.2
  printer   Vorbot - 0.4 nozzle: nozzle 0.4 mm, bed 350 x 350 x 325 mm
  process   0.20mm Standard @ Vobot: layer 0.2 mm, 4 walls (arachne), supports off
  filament 1 Lök PLA @ Vorbot (PLA)
  filament 2 Generic PETG @ Vorbot (PETG)
```

Then add it to the project. `new_project.py` copies it into `slicer/`
and adds the `[slicer]` table; a new `freecad-project.toml` takes its
printer, nozzle, layer height, build volume, material and supports:

```bash
python3 <skill>/scripts/new_project.py cad --slicer ~/Downloads/vorbot.3mf --filament 2
```

```toml
[slicer]
project = "slicer/vorbot.3mf"
filament = 2                    # 1-based, of the project's filaments
# path = "/path/to/OrcaSlicer"  # when it is not found by itself (or ORCASLICER)
```

`make.sh` runs it after the export, when the `[slicer]` table is there:

```bash
sh fctools/run.sh fctools/slice_check.py out --profile freecad-project.toml
```

```text
PASS profile - Vorbot - 0.4 nozzle, 0.20mm Standard @ Vobot, Generic PETG @ Vorbot; agrees with [print]
WARN profile - saved by OrcaSlicer 2.4.2, sliced with 2.5.1: the person's slicer can differ
PASS tray_stand: sliced - 5h 13m 8s, 138.65 g; out/SLICE/tray_stand.3mf
WARN tray_stand: overhang wall - z 35.4, centre (1.3, 47.5), 1.4 x 1.4 mm
PASS tray_stand: bridges - 4; the largest, with its anchors, z 1.2, centre (-95.0, 55.0), 10.9 x 11.0 mm
PASS tray_stand: support - none (support is off in the process)
OK: 2 warning(s)
```

Each part's 3MF (from `export.py --laid-out`) goes into a copy of the
person's project in place of its model, centred on the bed, and is sliced:

| Line | Means |
| --- | --- |
| `profile` | the project agrees with `[print]`: nozzle, layer height, build volume, the filament's material, supports. A mismatch fails: the checks would judge one printer and the slicer another. Fix the table or ask for the right project; never edit the project |
| `sliced` | it sliced; the print time and filament, and the copy to open in OrcaSlicer |
| `starts in mid-air` (FAIL) | a region whose first layer has nothing printed under any of it in the layer before: a lip, rim or piece standing on nothing, which prints as loose strings. It costs one more read of the G-code, near each overhang's first layer (under a second on a 5-hour print) |
| `overhang wall` | walls the slicer prints over air, by height and place in the part's frame on the bed (as `print_check.py` reports): match each to a feature. Hole-in-hole steps show here, as expected (the hole's outline over the step below). One where `print_check.py` found no overhang is the slicer's finding: look at the place (the example above was a broken mesh from a STEP import, floating in a hole) |
| `bridges` | bridges over air, by place; their lines run on into the walls each side, so a region is wider than its gap, and the gap is `print_check.py`'s to judge |
| `support` | support the slicer added: an error with `supports = false` |

`NOT CHECKED` (exit 3): no `[slicer]` table, no OrcaSlicer, no exported
3MF or STL. It checks the OrcaSlicer installed here; another version on
the person's machine can slice differently (the `profile` warning says
when the project was saved by another one). `out/SLICE/` keeps each part
in the person's profile (`.3mf`) and its G-code.

## Hand off

Say the printer, process and material the checks judged with, each
part's orientation on the bed, the printing features the build drew (and
any membrane to drill out), the findings left with their numbers, the
slicer's time and filament, and the values that need a test print (fits,
inserts, snap arms). If the parts were not sliced (no OrcaSlicer, no
project), say so. Point the person
to the 3MF (or STL) to slice, not the STEP: a slicer's STEP import is a
mesher nothing here has checked ([Export](export.md)).
