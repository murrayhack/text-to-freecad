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
```

`print_check.py` and `export.py --laid-out` read it, found from the model's
folder upwards. Put the clearances the build uses on the Dims sheet too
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
- **Walls** at least `min_wall_mm` (two lines, 0.8 mm), better three or
  four lines (1.2-1.6 mm) for anything that takes a load. A wall thinner
  than one line (0.45 mm) does not print. Make wall thicknesses multiples
  of the line width where it matters, so the slicer does not leave gaps.
- **Overhangs.** A downward face steeper than `max_overhang_deg` from
  vertical needs support. Instead: a 45 degree chamfer where a flat ceiling
  would be (`pocket(..., taper=-45)`, or a chamfer feature), a teardrop or
  a flat top on a horizontal hole larger than about 8 mm, a slope under a
  ledge. A flat ceiling up to `max_bridge_mm` wide bridges.
- **The bed edge.** Chamfer the edges on the bed (0.4-0.6 mm, 45 degrees)
  rather than fillet them: a fillet there is an overhang that starts at the
  first layer, and a chamfer also hides the first layer's squash (elephant
  foot). Fillets are fine on the top and on vertical edges.
- **Holes.** Vertical holes print smaller than drawn: add
  `hole_compensation_mm` to the diameter. Horizontal holes print slightly
  oval with a sagging top; for a precise one, drill or ream it, or make it
  vertical. Screws: M3 clearance 3.4 mm, M3 tapped into plastic 2.5-2.8 mm,
  M2.5 clearance 2.9 mm, plus compensation.
- **Heat-set inserts.** The hole is the insert maker's figure (often its
  outer diameter less 0.1-0.2 mm), 0.5-1 mm deeper than the insert for the
  plastic it pushes ahead, with at least 1.5-3 mm of wall round it. Mark
  the hole ASSUMED until the insert's datasheet is in hand.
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
| `overhang FaceN` | a downward face steeper than `max_overhang_deg`, not on the bed: an `overhang`, a `ceiling` (flat, wider than `max_bridge_mm`), a `horizontal round`; an error with `supports = false`, a warning with `supports = true`. A `bridge` (flat, narrower) and a `small hole` (horizontal, up to 8 mm) warn |
| `wall FaceN` | sampled thickness under `min_wall_mm` (warning) or under one line, nozzle x 1.125 (error), with the thinnest place found |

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

## Hand off

Say the printer and material the check judged with, each part's
orientation on the bed, the findings left with their numbers, and the
values that need a test print (fits, inserts, snap arms).
