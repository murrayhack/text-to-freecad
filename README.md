# text-to-freecad

**Describe a part, get a real parametric FreeCAD model.** An agent skill
that turns a conversation into FreeCAD 1.1 PartDesign bodies built from
**fully constrained sketches**. Every dimension is a named constraint
driven by a spreadsheet, the model is built headless from Python, and it
is checked after every change. If you 3D print, the parts are designed for
your printer from the first sketch.

<p align="center">
  <img src="docs/l-bracket.png" alt="A printed L-bracket with bend radii, a gusset and M4 holes" width="45%">
  <img src="docs/sd-box.png" alt="An SD-card box with a friction-fit lid" width="45%">
</p>

Open the result in FreeCAD and it behaves like any model you drew by hand.
Change a cell on the **Dims** spreadsheet, recompute, and every sketch,
pad and hole that depends on it follows. Nothing is a frozen mesh or a
lump of unconstrained geometry.

> **A vibe-coded project.** text-to-freecad was written with Claude Code,
> and the commits say so. It is tested (see below), but read the output of
> the checks rather than trusting it blindly. That goes for any CAD from
> an agent.

## Why

LLMs can write CAD code, but the result is usually a dead end: a solid
you can't edit, sketches with loose geometry that jumps when you touch
it, magic numbers buried in a script. This skill holds the agent to the
standard a careful human FreeCAD user works to:

- **Fully constrained or not saved.** A model with any sketch that still
  has degrees of freedom, or any conflicting or redundant constraint, is
  refused before it is written.
- **One source of numbers.** Every dimension lives on the spreadsheet with
  a note on where it came from: a datasheet, a measurement, you, or
  `ASSUMED`. Assumed values are listed when the agent hands the model back.
- **Checked, not hoped.** After each change the agent runs checks:
  recompute, sketch freedoms, valid solids, dimensions driven by the
  sheet, a resize test, and the model's own design intent (sizes, fits,
  clearances, interference, whether a part can actually go in or come
  out). A check only counts once it has been seen to fail.
- **Robust to FreeCAD's edge renaming.** Radii and chamfers go in the
  sketches, where they survive any resize, instead of fillet features
  that break when edges get renumbered.

## 3D printing, when you want it

Add a `freecad-project.toml` with a `[print]` table and every part in the
project is designed and checked for FDM:

```toml
[print]
printer = "Bambu Lab P1S"
nozzle = 0.4
material = "PETG"
build_volume = [256, 256, 256]
max_overhang_deg = 45
supports = false
clearance_mm = 0.2

[parts.bracket]
up = "-y"          # how it lies on the bed: model as used, print as laid out
```

The print check turns each part the way it prints and reports overhangs,
bridges, thin walls, contact with the bed and fit in the build volume. It
can also rank the six orientations for you. STL and 3MF exports come out
already laid on the bed. Without a `[print]` table, none of this applies,
so the skill works just as well for machined or purely digital models.

Holes are drawn to print well. A hole that starts over a cavity, such as
a counterbore or nut pocket printed face-down, is bridged in layer steps
("hole-in-hole"), or closed with a sacrificial layer to drill out. A
horizontal hole gets a teardrop top. Heat-set insert holes come from a
table of common inserts (M2 to M8), or from your own inserts and test
prints in the project file. Hole-in-hole and teardrops can each be turned off in
the project's `[features]` table, and the build then draws the plain
hole:

```toml
[features]
hole_in_hole = true
sacrificial_layer = true   # used when hole_in_hole is off
teardrop = false
```

### Sliced with your own printer profile

Give the agent an OrcaSlicer project saved with your printer, process and
filament selected (one you already printed from will do). It copies it
into the project, sets the `[print]` table from it, and after each export
slices every part with exactly those settings:

```text
PASS profile - Vorbot - 0.4 nozzle, 0.20mm Standard @ Vobot, Generic PETG @ Vorbot; agrees with [print]
PASS tray_stand: sliced - 5h 13m 8s, 138.65 g; out/SLICE/tray_stand.3mf
PASS tray_stand: overhang walls - none
PASS tray_stand: support - none (support is off in the process)
```

A profile that disagrees with the `[print]` table fails, so the checks and
the slicer always judge the same printer. Overhang walls the slicer finds
are reported by place, and `out/SLICE/` keeps each part ready to open in
OrcaSlicer. Slice the exported 3MF rather than the STEP: a slicer meshes a
STEP with its own importer, and OrcaSlicer 2.4.2 once meshed a clean STEP
with a sheet of triangles floating in a screw hole.

```text
PASS l_bracket: fits - 40.0 x 40.0 x 20.0 mm in 256 x 256 x 256
PASS l_bracket: bed - 288 mm2 on the bed
WARN l_bracket: overhang Face8 - small hole, 14.36 mm2 at z 7.75
PASS l_bracket: overhangs - none steeper than 45 deg from vertical
PASS l_bracket: walls - no sampled wall under 0.8 mm
OK: 2 warning(s)
```

## Install

You need **FreeCAD 1.1 or later**. On macOS it is found in
`/Applications/FreeCAD.app`; elsewhere, `freecadcmd` must be on your PATH
(or set `FREECADCMD` and `FREECAD`). The slice check, optional, needs
**OrcaSlicer** (found in `/Applications`, on the PATH, or by
`ORCASLICER`).

As a Claude Code plugin:

```bash
claude plugin marketplace add murrayhack/text-to-freecad
claude plugin install text-to-freecad@murrayhack
```

Or copy (or symlink) `skills/freecad` into `~/.claude/skills/`. The skill
is plain Markdown and Python, so any agent that reads skills can use it.

## Use

Just ask:

> *"Make me a 3D-printed L-bracket for M4 screws, 40 mm legs, 20 mm wide.
> I print PETG on a P1S."*

The agent sets up a project:

```text
cad/
  dims.py                 the spreadsheet's rows: every number, with its source
  build.py                writes bracket.FCStd
  check.py                what this part is for, measured
  make.sh                 build -> check -> print check -> export -> slice check
  freecad-project.toml    printer, limits, orientation, slicer profile
  slicer/                 your OrcaSlicer project: the printer, process and filament to slice with
  fctools/                the skill's scripts, copied in so the project builds on its own
```

It then writes the model and runs `sh cad/make.sh` until every check
passes. When it hands back, it tells you what it checked, what it
assumed, and what still needs a test print.

One thing to know: **the script is the source.** `make.sh` rebuilds the
`.FCStd` from `dims.py` and `build.py`, so a change made only in FreeCAD's
window is lost on the next build unless it also goes into those files. Tell
the agent what you changed, or change the spreadsheet values in `dims.py`.

## Examples

| | |
| --- | --- |
| [`examples/l-bracket`](examples/l-bracket) | Bend radii drawn in the sketch, and a gusset placed so the bracket prints on its side without support. Its resize test once caught a fillet that broke when the bracket was widened. |
| [`examples/flanged-bushing`](examples/flanged-bushing) | A revolved half-section with its chamfer in the sketch, sized for an 8 mm steel shaft with print hole compensation. |
| [`examples/sd-box`](examples/sd-box) | Two bodies that fit together: a box and a friction-fit lid, checked for interference, lip clearance and lifting straight off. |

The bushing and the box were built by fresh agents that were given only
the skill, as a blind test of its instructions.

## Development

```bash
sh tests/run.sh
```

This runs planted-failure tests, which check that each check fails on
what it guards against, then builds and checks every example. It takes
about a minute. [AGENTS.md](AGENTS.md) is the guide for working on the
repository, and [DECISIONS.md](DECISIONS.md) records every decision and
why. Issues and pull requests are welcome; if you improve the skill in a
copy of your own, please send the improvement back.

## Credits and licence

The skill's method (a task table, a check loop, an honest hand-off) is
adapted from [text-to-cad](https://github.com/earthtojake/text-to-cad)
(MIT; see [NOTICE](NOTICE)). Its FreeCAD practice comes from modelling a
real enclosure with fully constrained sketches. The printable features
(hole-in-hole bridging, sacrificial layers, teardrops), the insert table and the printing
rules in [Printable features](skills/freecad/references/printable-features.md)
follow [text-to-3d-print](https://github.com/KevinNortier/text-to-3d-print)
by Kevin "word bender" Nortier (MIT; see [NOTICE](NOTICE)), redrawn for
FreeCAD.

text-to-freecad is licensed under the
[GNU General Public License v3.0 or later](LICENSE). You may use it for
anything. If you distribute it, or a modified version, you must do so
under the same licence and with its source.
