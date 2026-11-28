# Printable features

Shapes that print without slicer supports where the plain shape would
not. Read [3D printing](3d-printing.md) first; this is for the features
it points to. Z is up as printed.

## The helpers and `[features]`

Two helpers draw a feature in the shape the project asks for:
`Body.floating_hole` and `Sketch.teardrop`. They read the `[features]`
table of `freecad-project.toml` (found from the model's folder upwards),
and each feature can be turned off by itself. When a feature is off, its
helper builds the plain shape, so `build.py` stays the same either way.
Rebuild after changing the table.

```toml
[features]
hole_in_hole = true             # a hole starting over a cavity: bridged in layer steps
sacrificial_layer = true        # with hole_in_hole off: a membrane to drill out instead
teardrop = true                 # a horizontal hole gets a pointed top
bridge_step_layers = 1          # layers per hole-in-hole step
sacrificial_layers = 1          # layers in a membrane
```

- Each feature is on unless the table sets it to false.
- With no `[print]` table nothing is printed, and every feature is off.
- A misspelt key is refused.
- The sizes come from `[print]`: `layer_height` for the steps and the
  membrane, and `max_overhang_deg` for the teardrop's flanks.
- The build prints what each helper drew, for the hand-off. Here is the
  same hole built three times: with the defaults, with `hole_in_hole`
  off, and with both off:

```text
block hole: hole-in-hole, 2 steps of 0.2 mm
block hole: a sacrificial layer 0.2 mm thick: drill it out
block hole: plain: it starts in mid-air
```

## A hole over a cavity (hole-in-hole)

Some holes start on the ceiling of a larger cavity as printed. Examples
are a counterbore or a nut pocket printed face-down, or a recess with a
screw hole above it. The first layer over the cavity bridges, but the
hole's outline in that layer has nothing under it, so it sags and
strings. Cut the cavity first, then:

```python
b.floating_hole("screw", D.HOLE_D, D.CBORE_D, at=D.CBORE_H, cx=D.X, cy=D.Y)
# a part printed up = "-z": the nut pocket cut down from its top face
b.floating_hole("bolt", D.M3, (D.NUT_W, D.NUT_L), at=D.THK - D.NUT_H, up=False)
```

| Argument | Meaning |
| --- | --- |
| `cavity` | The cavity's diameter, or `(w, h)` for a rectangle. It is centred on (`cx`, `cy`), like the hole |
| `at` | Where the cavity's ceiling lies: an offset along `plane`'s normal, as in `Body.sketch` |
| `up` | `True` when, as printed, the hole runs on along the plane's normal. For a part printed `up = "-z"`, a hole going down in the model goes up as printed |
| `depth` | How far the hole runs from `at`. `None` means through all |
| `octagon` | Adds a third step. It is on by default for holes of 8 mm and over |

With `hole_in_hole` on, the hole starts in steps. Each step is
`bridge_step_layers` x `layer_height` tall, and each bridges onto the
step below it:

1. **A slot,** the hole's width, running across the cavity's shorter side.
   The first bridges span the cavity on either side of it.
2. **A square,** the hole's size. Its edges bridge across the slot.
3. **An octagon** (optional), bridging the square's corners.
4. **The round hole,** which carries on from there.

A step must be exactly one sliced layer tall. A step taller or shorter
than the layer the slicer prints bridges badly, so the steps follow
`layer_height` and change when the profile does. `slice_check.py` fails
a project whose layer height disagrees.

With `hole_in_hole` off and `sacrificial_layer` on, the hole starts
`sacrificial_layers` layers above the ceiling instead. The cavity's
ceiling bridges whole, and the person drills it out after printing. Say
so at the hand-off. With both off, the hole starts in mid-air.

What the checks say:
- `print_check.py` counts the steps rather than warning on each one:
  `PASS block: overhangs - ...; 12 hole-in-hole step(s)`.
- It still judges the first bridge by the whole cavity's span.
- A plain hole on a bridge warns with `1 hole(s) starting on it in
  mid-air (Body.floating_hole)`.
- A membrane passes the wall check as `sacrificial membranes 0.2 mm
  thick: drill them out`.
- `slice_check.py` still shows an `overhang wall` at the steps' heights.
  That is the hole's own outline over the step below, which is expected.
  The steps give that outline straight edges to bridge between, so it
  doesn't sag.

The steps weaken the ceiling slightly. Keep about two layers of material
above the last step, beyond what the part needs.

## A horizontal hole (teardrop)

A round hole whose axis lies flat on the bed has a ceiling at its top.
`print_check.py` warns on it as a `small hole`, and fails it as a
`horizontal round` when it is wider than 8 mm. Draw it as a teardrop
instead:

```python
s = b.sketch("cross", "XZ")
s.teardrop(D.PIN_D, D.X, D.Z, "cross", up="+y")
b.pocket("cross", s, D.WID + 2, midplane=True)
```

- `up` is the sketch direction that faces up as printed. That depends on
  the plane's frame (see `Body.sketch`) and on the part's `up` in
  `[parts]`.
- The two flanks are tangent to the circle at `max_overhang_deg` from
  vertical, so `print_check.py` passes them.
- The point stands higher above the centre than the circle does, by d/2
  x (1/sin(angle) - 1), which is 0.21 d at 45 degrees. Leave material
  for it.

A teardrop suits screws, rods and cable runs. A bore that must be round
all the way round, such as a bearing seat or a pin that turns, should be
printed vertical, or printed undersize and reamed.

On OrcaSlicer's default profile, a 5 mm horizontal hole drawn round
showed an overhang wall 1.5 mm wide at its top. Drawn as a teardrop, all
that was left was a 0.1 mm point.

## Without helpers yet

These are drawn by hand with sketches and features, each dimension on the
sheet. The values are starting points. Test-print any fit that matters
(see [3D printing](3d-printing.md#design-it)).

- **Corner reliefs:** printed inside corners come out round, so a square
  part does not seat fully in a square pocket. Cut a relief into each of
  the pocket's inside corners:
  - **dogbone:** a circle about two lines across (0.8 mm), on the
    corner's diagonal;
  - **T-bone:** the same circle, moved along one wall, for when the
    other side is visible.
- **Captive nuts:** a hex pocket, across flats + 0.15 mm a side.
  - A slot from the side to slide the nut in is easiest.
  - A buried nut needs a pause at height. Round the pocket's top up to
    a whole number of layers, and tell the person to pause before the
    first layer that covers it. Close the top with `floating_hole`.
- **Magnets:** a pocket at `press_fit_mm` interference, open to a face.
  A buried magnet takes a pause at height, like a buried nut.
  - Glue alone does not hold a magnet reliably.
  - Mark the polarity when a pair must attract.
- **Splitting a part** that exceeds the bed, or that has no orientation
  that prints:
  - Cut on flat faces, away from fits and load paths, so each piece has
    a face for the bed.
  - Align the pieces with at least two pins, as far apart as the face
    allows.
  - Print the pins separately, lying on a flat side (a D shape). A pin
    printed in its own hole fuses to it.
  - Make each pin 2-3 x its diameter long, and each hole the pin plus
    0.1 mm a side for a snug fit, or 0.2 mm for glue.
- **Dovetails:** flanks at about 15 degrees from the direction they slide
  in, laid flat in XY.
  - Clearance on the sliding flanks only, taken off the male part:
    `clearance_mm`, or about 0.1 mm for a joint that stays assembled.
  - Chamfer the entry ends.
- **Support fins:** for a part that must print in an orientation needing
  support (usually for strength), where slicer support would scar a face.
  - A thin wall 0.2 mm off the part, tied to it by horizontal tines one
    layer tall, more of them near the bed.
  - A pad under the fin.
  - Place fins on edges, not mid-face, and say they are to be broken off.
- **Mouse ears:** discs 10 mm across and two layers thick, on the bed at
  sharp corners of a part that warps (ABS, ASA, PC, PA). Snap them off
  afterwards.

## Materials

What changes in the design, not in the slicer:

| Material | Design for it | Avoid |
| --- | --- | --- |
| PLA | Stiff; good bridges and overhangs | Snap fits (brittle), anything over about 60 °C |
| PETG | Clips and outdoor parts, up to about 80 °C. Give fits about 0.05 mm more a side; bridges a little shorter | Long bridges, very tight fits |
| ABS, ASA, PC | Heat; ASA outdoors. They shrink and warp: round the corners, maximise bed contact, add mouse ears | Large flat parts without an enclosure |
| PA (nylon) | Tough; hinges, gears, snap fits | Precise fits without a test print |
| TPU | Flexible parts; walls 1.5-2.5 mm | Bridges, overhangs, fine detail |
| Silk, wood- or metal-filled | Looks | Loads, clips, threads (weak layers) |
| Carbon- or glass-filled | Stiff, stable brackets | Impacts, snap fits; needs a hardened nozzle |

Shrinkage (ABS, ASA, PC, PA) is compensated in the slicer's scale, not
in the model, so the model keeps its nominal sizes.

These rules, and the hole-in-hole and teardrop geometry, follow
[text-to-3d-print](https://github.com/KevinNortier/text-to-3d-print)
(MIT; see NOTICE). The checks and the slices above are this skill's own.
