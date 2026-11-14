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
