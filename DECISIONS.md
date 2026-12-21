# Decisions

Every decision made for text-to-freecad (texttofreecad until D-14). IDs are in the order decisions were
recorded, and the date is when each was made. Nothing is deleted. When a
later decision overrules an earlier one, the earlier entry stays, its status
becomes **Superseded**, and it names what replaced it.

Status values:

- **Active:** in force.
- **Superseded by D-n:** overruled; D-n is what holds now.
- **Open:** a choice that has been named but not yet made.
- **Rejected:** considered and turned down. Kept so it is not proposed again
  without a new reason.

"Decided by" is who made the call: the user, or Claude as a recommendation
the user accepted without changing it.

## Index

| ID | Date | Decision | Status |
| --- | --- | --- | --- |
| D-1 | 2026-11-14 | Our own skill, not a fork of text-to-cad | Active |
| D-2 | 2026-11-14 | Fork text-to-cad and open a PR | Rejected |
| D-3 | 2026-11-14 | FreeCAD 1.1 or later; models built by script, fully constrained, spreadsheet-driven | Active |
| D-4 | 2026-11-14 | 3D printing as a reference and a project profile, not a separate skill | Active |
| D-5 | 2026-11-14 | Projects copy the skill's scripts into `fctools/` | Active |
| D-6 | 2026-11-14 | Every FreeCAD script runs through `run.sh` | Active |
| D-7 | 2026-11-14 | Radii in sketches; fillet and chamfer features only where a sketch cannot reach | Active |
| D-8 | 2026-11-14 | Pictures from FreeCAD's own window | Active |
| D-9 | 2026-11-14 | Parts placed by spreadsheet expressions, not the Assembly workbench | Active |
| D-10 | 2026-11-14 | Repository laid out like paperpod-mini: AGENTS.md, DECISIONS.md, TASKS.md | Active; its commit-footer rule superseded by D-12 |
| D-11 | 2026-11-14 | Examples' exports (`out/`) are not committed | Active |
| D-12 | 2026-11-14 | Commits keep Claude's Co-Authored-By footer | Active |
| D-13 | 2026-11-14 | Licence: GPL-3.0-or-later, replacing MIT | Active |
| D-14 | 2026-11-14 | Published as murrayhack/text-to-freecad, public | Active |
| D-15 | 2026-11-14 | Slice the exported 3MF, not the STEP | Active |
| D-16 | 2026-11-15 | A slice check in OrcaSlicer, with the person's own project as the profile | Active |

### D-1: Our own skill, not a fork of text-to-cad
2026-11-14 · User, on Claude's recommendation · **Active**

text-to-cad (earthtojake/text-to-cad, 0.11.10) is a platform built on
build123d: three PyPI distributions, a daemon that replays builds, a viewer,
an MCP server, its own document format, and a release process every skill
is written against. Its own guide places FreeCAD only as an external
program and an "Open in" target. FreeCAD's way of modelling (a feature tree,
a constraint solver, a spreadsheet, the `.FCStd` as the deliverable) does
not fit its document model, and build123d has no sketch solver, so fully
constrained sketches could not be a reference inside its cad skill.

What we kept from it is the method: a task table at the top of SKILL.md,
references one level deep, a **Check each change** loop where a check is
trusted once seen to fail, real commands with real output, a hand-off that
lists checks, assumptions and what was not checked, and designing for the
process from the first line. Its MIT licence allows reuse with attribution.

A small contribution upstream later (showing `.FCStd` files in its viewer)
stays possible and is a much easier sell than a skill.

### D-2: Fork text-to-cad and open a PR
2026-11-14 · User, on Claude's recommendation · **Rejected**

Considered first. Rejected for D-1's reasons: most of the work would go
into meeting text-to-cad's release, test and multi-host requirements for an
engine that does not fit, with a likely "export STEP and open it in
FreeCAD" at the end.

### D-3: FreeCAD 1.1 or later; models built by script
2026-11-14 · User (version); Claude's approach, from paperpod-mini · **Active**

The user works in FreeCAD 1.1 or later. A model is a Python build script
that writes the `.FCStd`: PartDesign bodies of fully constrained sketches,
every dimension a named constraint whose value is an expression on a Dims
spreadsheet, the spreadsheet's rows in `dims.py`. This is how paperpod-mini's
BMO case was built (its D-98, D-101, D-104), where it proved itself over
many revisions: the Part-primitive model before it could not take a sloped
ledge, and the sketch model could.

The cost, carried over: a rebuild overwrites changes made only in
FreeCAD's window. The skill says so at every hand-off.

`fclib.Model.save()` refuses to write a model in which a sketch is not
fully constrained or a feature fails.

### D-4: 3D printing as a reference and a project profile
2026-11-14 · Claude's recommendation; the user asked for printing to be optional · **Active**

The user prints most of what they make, but not everyone using the skill
will. Skills cannot nest. A separate printing skill risks the agent
building with the core skill and never loading it, so printing is a
reference (`references/3d-printing.md`) that SKILL.md sends the agent to
when the request says the part is printed, or when the project's
`freecad-project.toml` has a `[print]` table. That file holds the printer,
nozzle, material, limits and each part's orientation, and
`print_check.py` checks against it. Without one, no printing rules apply.

The user has not yet named their usual printer, nozzle and material for a
default profile: **open**.

### D-5: Projects copy the skill's scripts
2026-11-14 · Claude · **Active**

`new_project.py` copies `fclib.py` and the check, export and snapshot
scripts into the project's `fctools/`, with their version, as paperpod-mini
kept its `sketch_lib.py` beside its model. A project then builds on any
machine with FreeCAD, without the skill installed, and a skill update
cannot change an old project's model without `--update`.

### D-6: Every FreeCAD script runs through run.sh
2026-11-14 · Claude, from measurements · **Active**

Measured on FreeCAD 1.1.4: `freecadcmd script.py` exits 0 when the script
raises, so a failed build looks like a success, and it opens extra
arguments as files. paperpod-mini worked round this by grepping output for
PASS. `run.sh` runs the script through `runpy` under `freecadcmd -c`, where
an exception exits 1 and `sys.exit` codes pass through, hands arguments over
in the environment, and strips freecadcmd's carriage returns and banners.
`run.sh --gui` does the same in FreeCAD's window and closes it even when
the script fails before reaching `fclib.gui_run` (an import error once left
a window open and the command hanging).

### D-7: Radii in sketches
2026-11-14 · Claude, from the L-bracket example · **Active**

The first L-bracket rounded its inside corner with a fillet feature, which
picks its edges by geometry when the build runs. The build passed; its
`check.py` then widened the bracket on the spreadsheet and the fillet
failed (`Invalid edge link`): the gusset had renumbered the edges. Drawn in
the section instead (`Sketch.outline`, a polygon with a radius per corner,
added for this), the same radius survives every resize. The skill now says
to put radii in sketches, use dress-up features only where a sketch cannot
reach, and give every dress-up feature a resize test.

### D-8: Pictures from FreeCAD's own window
2026-11-14 · Claude · **Active**

`freecadcmd` cannot render. `snapshot.py` runs in FreeCAD's window
(`run.sh --gui`), saves the 3D view, and closes the window: a second or two
on the person's screen. Alternatives not taken: offscreen Coin rendering
(fragile across builds), a matplotlib render of the mesh (poor), and
text-to-cad's `cad step snapshot` (a second install), which remains an
option if the window becomes a nuisance.

### D-9: Parts placed by expressions, not the Assembly workbench
2026-11-14 · Claude · **Active**

Electronics, vendor parts and mating parts are placed by expressions on the
same spreadsheet, as in paperpod-mini, so a resize moves them with
everything else and `check.py` measures fits, interference and paths. The
Assembly workbench's joints and solver are not used.

### D-10: Repository laid out like paperpod-mini
2026-11-14 · User · **Active**

AGENTS.md holds the guidance, CLAUDE.md points to it, DECISIONS.md is the
register and TASKS.md the log, as in paperpod-mini. paperpod-mini's rule of
no `Co-Authored-By` footer came along with it; **superseded by D-12**.

### D-11: Examples' exports are not committed
2026-11-14 · Claude · **Active**

Each example's `out/` (STEP, STL) is rebuilt by its `make.sh` in seconds and
git-ignored. The `.FCStd` is committed, so a model can be opened without
running anything.

### D-12: Commits keep Claude's Co-Authored-By footer
2026-11-14 · User · **Active** · Supersedes D-10's footer rule

The user removed the no-footer rule copied from paperpod-mini: this is a
vibe-coded project, and the history should say so. Commits and PR bodies
carry Claude's attribution lines.

### D-13: Licence: GPL-3.0-or-later
2026-11-14 · User; Claude advised on what it does · **Active** · Replaces the MIT licence of the first draft

The user wanted anyone to be able to use the skill, with copies obliged to
give back. GPL-3.0 is the standard licence closest to that, with one
difference the user was told: it obliges anyone who *distributes* a copy
or a modified version to do so under the GPL with its source, so changes
stay open, but it cannot oblige them to send those changes to this
repository. No widely used open licence can; contributions back come by
asking (CONTRIBUTING, issues, PRs). AGPL-3.0 would add network use and was
not needed for a local skill.

Compatibility: text-to-cad is MIT, which may be included in GPL work as
long as its notice is kept; it is, in `NOTICE`. Only structure and wording
were borrowed, no code. FreeCAD is LGPL-2.1+, and the scripts only call it.

A consequence to know: `new_project.py` copies the scripts (GPL) into each
project's `fctools/`. Using them privately carries no obligation; a person
who distributes a project with `fctools/` distributes GPL code with it.
Their own model files are theirs.

### D-14: Published as murrayhack/text-to-freecad
2026-11-14 · User · **Active**

The repository is public on GitHub as `murrayhack/text-to-freecad`, and the
plugin is named `text-to-freecad`. The local folder keeps its old name.

### D-15: Slice the exported 3MF, not the STEP
2026-11-14 · User, on Claude's finding · **Active**

The user saw a mid-air overhang above the mic-stand's M3 insert hole in
OrcaSlicer. The model was sound (the hole only narrows going down), and
the same STEP meshed by FreeCAD sliced clean. The mesh OrcaSlicer 2.4.2
had made from the STEP was not: non-manifold, self-intersecting, in two
pieces, with a sheet of triangles across the hole where its chamfer meets
the bore. A slicer's STEP import is a mesher nothing in the skill checks,
so the skill hands over the 3MF it exports (meshed by FreeCAD, laid out)
and says why at the hand-off.

### D-16: A slice check in OrcaSlicer, with the person's own project as the profile
2026-11-15 · User (a slice check that configures the right printer profile); Claude's design · **Active**

`print_check.py` judges the CAD geometry, so it could not have seen D-15's
broken mesh. `slice_check.py` slices each exported part with OrcaSlicer's
command line and reports what the slicer makes of it: overhang walls,
bridges and support by place, the print time and filament.

The profile is an OrcaSlicer project (`.3mf`) the person saved with their
printer, process and filament, copied into the model project's `slicer/`
and named by a `[slicer]` table. Alternatives not taken: resolving the
person's presets from OrcaSlicer's folders (2.5 packs its system profiles
into binary `.opc` files, and user presets inherit from them, so nothing
on disk holds the full settings); splitting a project's settings into
machine, process and filament files for `--load-settings` (a merged file
crashed the command line, and the key sets are not written down
anywhere); slicing the person's project beside the part (its own model
takes the bed). Instead the part's mesh replaces the project's model in a
copy, which keeps every setting as the person saved it, and the copy is
kept in `out/SLICE/` to print from.

The skill asks for the project and confirms it with `--show`, and never
picks a profile itself. The project must agree with `[print]` (nozzle,
layer height, build volume, material, supports) or the check fails, so
the checks and the slicer judge the same printer: the mic-stand's
`build_volume` said 340 mm high where the user's Voron profile says 325.
Overhang walls warn rather than fail, as some are fine (a steep chamfer);
support with `supports = false` fails. Run on Orca 2.4.2's mesh from D-15,
the check reports the overhang wall at the hole. It checks the OrcaSlicer
installed where it runs, and warns when the project was saved by another
version. The tests make their profile from OrcaSlicer's defaults, so no
person's settings are committed.


### D-17: Printable features from text-to-3d-print, each one opt-out per project
2026-11-28 · User (adopt text-to-3d-print's printing features; each can be turned off in a project); Claude's design · **Active**

[text-to-3d-print](https://github.com/KevinNortier/text-to-3d-print) (MIT)
adds design-for-printing helpers to text-to-cad, in build123d. Its
knowledge is adopted here, not its code. Its geometry is redrawn as fclib
features: hole-in-hole bridging and sacrificial layers in
`Body.floating_hole`, and teardrops in `Sketch.teardrop`. Its other rules
(nut traps, magnets, splits, dovetails, support fins, corner reliefs,
materials) go into `references/printable-features.md` as guidance, with
no helpers yet. Its `printer.toml` and its importer for OrcaSlicer presets
are not taken, because `[print]` and the person's Orca project (D-16)
already do that job.

Before, a hole starting over a cavity was a plain pocket, and a
horizontal hole a circle, which `print_check.py` warned about as a
`small hole`. Now the helpers draw each feature as the project's
`[features]` table says. Each feature is on unless set false, and off
means the plain shape, so opting out needs no change to `build.py`.
Without a `[print]` table every feature is off. The step height and the
membrane come from `[print] layer_height` and the teardrop's flanks from
`max_overhang_deg`, as numbers at build time rather than sheet cells: the
slicer's layer is the profile's to say, and `slice_check.py` checks it
against the project.

`print_check.py` changed with it:
- It counts a hole-in-hole step (a bridge resting on a step one to three
  layers below) instead of warning on it.
- It judges a flat ceiling by the opening under it (its section half a
  layer below). The pieces a slot splits a ceiling into had read as 3 mm
  bridges over a 12 mm cavity.
- It names a bridge with a hole starting on it.
- With sacrificial layers in use, it takes a flat skin of exactly their
  thickness for a membrane, not a thin wall.

Sliced on Orca's defaults, the teardrop took a 5 mm hole's top from a
1.5 mm overhang wall to a 0.1 mm point. The hole-in-hole steps still show
as overhang walls at their heights (the hole's outline over each step),
so the reference says that is expected, rather than claiming the slicer
sees no difference. Building the test turned up an unrelated bug, fixed
here too: `slice_check.py` failed when the out folder was a relative path.

### D-18: Heat-set inserts from a table, onto the sheet
2026-11-28 · User (add the insert table next); Claude's design · **Active**

Before, an insert hole was a row someone worked out by hand: "the maker's
figure, often its outer diameter less 0.1-0.2 mm, ASSUMED". The mic-stand
guessed 4.6 mm for an M3 insert 5 mm across. Now `fctools/inserts.toml`
holds text-to-3d-print's table of 17 knurled inserts (MIT; NOTICE).
`fclib.insert_rows(spec, prefix, near)` turns one into rows on the Dims
sheet (hole, depth, length, outer diameter, wall, boss, lead-in), each
with a note saying where it came from. `Body.insert_hole` cuts the holes
and a 45 degree lead-in from those rows.

Rows, not a helper with numbers inside, so the insert is spreadsheet-driven
like every other dimension, and a person can change a cell in FreeCAD.

A printed hole is the maker's figure plus the project's
`hole_compensation_mm`, the same rule as every printed vertical hole here,
rather than text-to-3d-print's separate insert oversize. A project's
`[inserts]` table either adds an insert (every field) or overrides one:
- `hole` is always the maker's figure;
- `printed_hole` is a size from a test print, drawn as it is.

The two are separate keys because one key meant two things, depending on
whether the entry was new. A project insert marked `default` wins its
thread. The table's figures are not re-checked here, so its notes stay
ASSUMED until a datasheet or a test print.

### D-19: A body is one solid, and the checks get run in every project
2026-12-21 · User (adopt the paperpod-mini lid report's recommendations; make the G-code check cheap or optional); Claude's design · **Active**; Allow Compound off superseded by D-21

paperpod-mini's redesigned lid printed with its lip as loose strings over
the lid. The lip had been placed relative to the front shell, 0.15 mm inside
its walls, so it stood over the lid's own hollow, touching nothing.
FreeCAD's PartDesign bodies allow a compound by default, so the pad just
added a second solid. The build passed, the STL exported both pieces, and
the project's own checks proved that the lip was there, not that it was
attached. This skill's `check_model.py` and `print_check.py` would both
have refused it, but that project builds with its own scripts and never
ran them. After a context reset the skill was not loaded again.

What changed (fclib 0.4.0):
- **fclib turns off Allow Compound** on every body, so the feature fails the
  build, and `m.save()` explains it: a piece standing apart. A part meant to
  be several pieces says so, `m.body(name, solids=N)`, which stores a
  `Solids` property that `check_model.py` and `print_check.py` read.
  `print_check.py` then requires every piece to start on the bed.
- **Failures say where.** For a wrong solid count, `check_model.py` and
  `print_check.py` give each piece's volume and place, and whether it
  touches anything.
- **print_check** calls a downward cylinder a hole only when it is concave.
  A fillet on a bottom edge is an overhang, as `3d-printing.md` already
  said.
- **slice_check fails a region that starts in mid-air:** its first layer has
  nothing printed under any of its island in the layer before. It is always
  on, with no setting. It reads the G-code once more, only for the layers
  where overhangs start and only near them. It measured under a second on a
  5-hour print, where slicing took most of the check's 2 seconds. Orca
  refuses outright a part with whole empty layers, so this catches the case
  the slicer prints.
- **SKILL.md:**
  - It has a row for a project with its own build scripts: keep the
    pipeline and run `check_model.py` and `print_check.py` after it.
  - The first time it works on a project, the skill adds a line to that
    project's AGENTS.md or CLAUDE.md, so it is loaded again after a reset.
  - It has the rule that every feature stands on its own part's material,
    as printed (also in `partdesign.md`).
  - `checks.md` says that finding material is not finding it attached.

### D-20: A short overhang is a ledge, a warning
2026-12-21 · User (the hook grooves and the lid's edge "print perfectly"; add the ledge rule); Claude's design · **Active**

`print_check.py` failed two features on paperpod-mini that the user prints
cleanly:
- the front shell's hook grooves, flat 90 degree ceilings that stick out
  about half a millimetre from the wall they are cut into;
- the lid's 1.5 mm fillet on the bed edge, whose part steeper than
  45 degrees is the first 0.44 mm.

It judged any downward face steeper than `max_overhang_deg` as needing
support, however little it sticks out. A groove's ceiling was also measured
against the shell's whole inside, so it was taken for a 73.6 mm ceiling.

Now `print_check.py` measures how far an overhang sticks out past the
part's section half a layer below it. It takes the corners, edge middles
and centres of the face's steep triangles. Up to `max_ledge_mm` the
overhang is a `ledge`, a warning. The setting is in `[print]`, and its
default is 2 line widths (0.9 mm for a 0.4 nozzle): a slicer prints a line
or two over air, held by the wall beside it. A 4 mm shelf still fails, and
so does a 3 mm bed-edge fillet.

Not covered yet: a flat shelf on a part's outside, over no closed opening,
is still called a "bridge" by its narrower side (a warning). It is held on
one side only, so it should be judged by how far it sticks out.

### D-21: The solid count is checked when the model is saved, not per feature
2026-12-21 · Claude, found putting paperpod-mini on the rule · **Active** (supersedes D-19's Allow Compound off)

D-19 turned off Allow Compound on every body, so a feature that left a
second solid failed at once. paperpod-mini builds some parts from pieces a
later feature joins: feet padded before the plate over them, columns
before their beam, a strap before the bar it hangs from. Four features
failed, although every finished body was the one solid it should be.

So fclib leaves Allow Compound as FreeCAD sets it. `m.save()` counts each
finished body's solids against its `solids=N` (1 by default) and refuses
a mismatch, giving each piece's volume and place. The floating lid lip is
still refused at the build, only at the save rather than at its feature.

### D-22: slice_check puts the part on the project's first plate only
2026-12-21 · Claude, found slicing paperpod-mini with the user's BMO.3mf · **Active**

A person's working project often has several plates. paperpod-mini's
`BMO.3mf` has 15. `slice_check.py` copied every plate's metadata into its
one-plate job, and the filament sequence for all 15 too, so Orca refused
every part ("invalid plate index"). Now the job takes the first plate's
settings, numbered 1, and that plate's filament sequence. The project's
printer, process and filament settings are project-wide and unchanged.
`tests/fixtures/two_plates.py` makes the test's project two plates.

### D-23: A part can be printed on supports, in its own [parts] entry
2026-12-21 · User (the caps, the ESP holder and the board layer "are printed with support"); Claude's design · **Active**

`supports` was project-wide, in `[print]`. paperpod-mini prints most parts
without supports and a few with them. Now `[parts.NAME] supports = true`
marks one part as printed on supports:
- `print_check.py` warns its overhangs instead of failing them, and says
  "on supports";
- `slice_check.py` slices it with `enable_support` set on that object
  alone, as a person sets it on one object in OrcaSlicer, and reports its
  support regions as asked for.

The project's process stays the person's, supports off. The `[print]`
table still has to agree with it, and every other part is checked without
supports. The guidance is to design for no supports first: the entry
records how a part is printed, not a way past the check.

### D-24: A flat skin is judged by layers, not lines
2026-12-21 · Claude, found on paperpod-mini's board layer · **Active**

`print_check.py` failed paperpod-mini's board layer for a "wall" 0.3 mm
thick. It is the skin the charger clamp's blind pilots leave on the bed,
measured up through it. A vertical wall prints in lines across it, so one
thinner than a line is not there. A flat skin prints in layers, so 0.3 mm
is 1.5 layers of 0.2: thin, but printed. A flat sample under
`min_wall_mm` is now a `skin`: an error under one layer, otherwise a
warning that gives its layer count. Vertical walls keep the line rule.
`tests/fixtures/skin.py` plants a 0.3 mm skin (warns) and a 0.1 mm one
(fails).
