# Tasks

Completed work, dated, newest last, each saying where the result lives.
"Next" at the end is what remains.

## Done

### 2026-11-14

- Studied text-to-cad 0.11.10 (`text-to-cad/`, read-only) and paperpod-mini's
  FreeCAD case (`cad/`, DECISIONS D-93 to D-116) for what makes each work.
  Recommended our own skill over a fork; the user agreed (D-1, D-2).
- `git init` on `main`; `text-to-cad/` git-ignored (`.gitignore`).
- On the user's machine: `gh auth login` as murrayhack (run by the user), to
  read the private paperpod-mini repository.
- The skill, `skills/freecad/`:
  - `SKILL.md` and six references: sketches, PartDesign, parameters,
    checks, export, 3D printing.
  - `scripts/fclib.py`: the model library (spreadsheet, expressions, bodies,
    fully constrained profiles including `outline` with corner radii,
    check helpers).
  - `scripts/run.sh` (D-6), `check_model.py`, `print_check.py`, `export.py`,
    `snapshot.py`, `new_project.py`; `templates/project/`.
- Repository guidance as in paperpod-mini (D-10): `AGENTS.md`, `CLAUDE.md`,
  `DECISIONS.md`, `TASKS.md`; `README.md`, `LICENSE` (MIT, with
  text-to-cad's notice); `.claude-plugin/` manifests.
- `examples/l-bracket`, built while writing the skill. Its resize test
  caught a fillet whose edge link broke on resize, which led to
  `Sketch.outline` and D-7; its print check caught a gusset whose far face
  was a ceiling when printed on its side.
- Blind tests: two fresh agents (Sonnet), given only the skill, built
  `examples/flanged-bushing` and `examples/sd-box`, both passing every check.
  Fixed from their reports: snapshots caught the camera mid-animation
  (blank or wrong views) and hung on an unsaved document after an error;
  revolve angles warned as plain numbers; `new_project.py` had no
  `--material`; added fits between parts, sweep semantics, bought parts in
  printed holes, modelling in use and printing laid out, and a revolve
  example to the references.
- Found and fixed by `tests/run.sh`: `Model.save()`'s refusal printed
  nothing, as freecadcmd drops buffered output on exit.
- `tests/run.sh`: planted-failure tests for every check, and every
  example's `make.sh`. All pass (about 65 s).
- Removed the no-footer commit rule (D-12); relicensed to GPL-3.0-or-later
  with text-to-cad's MIT notice in `NOTICE` (D-13); renamed to
  text-to-freecad, rewrote `README.md` (with pictures in `docs/`) and the examples' READMEs, and published to GitHub as
  `murrayhack/text-to-freecad` (D-14).

- Traced a mid-air overhang the user saw above the mic-stand's M3 insert
  hole (`~/dev/3dprinting/mic-stand`) to OrcaSlicer 2.4.2's STEP import:
  its mesh of a clean STEP was non-manifold, with a stray sheet of
  triangles across the hole's chamfer. The STEP meshed by FreeCAD, and the
  exported 3MF, slice clean (Orca 2.5.1 CLI). `export.md`, `3d-printing.md`
  and SKILL.md now say to slice the 3MF or STL, not the STEP (D-15).

### 2026-11-15

- `scripts/slice_check.py` (D-16): slices each exported part in
  OrcaSlicer with the person's own project as the profile, checks the
  profile against `[print]`, and reports overhang walls, bridges, support,
  time and filament; keeps `out/SLICE/<part>.3mf` and its G-code.
  `new_project.py --slicer PROJECT.3mf [--filament N]` adds the project
  and the `[slicer]` table. Templates' and examples' `make.sh` export 3MF
  and run it. Docs: SKILL.md, `3d-printing.md` (Slice it), `export.md`,
  `README.md`. Tested on the user's Vorbot project against the mic-stand
  (a scratch copy): it caught the 340 vs 325 mm build height, and on Orca
  2.4.2's broken mesh the overhang wall at the insert hole.
- `tests/run.sh`: slice checks with a profile made from OrcaSlicer's
  defaults (skipped without OrcaSlicer). All pass.
- The user's mic-stand (`~/dev/3dprinting/mic-stand`, outside this
  repository): fctools updated, the Vorbot project added as
  `cad/slicer/vorbot.3mf` (`--slicer`, filament 2, PETG), `build_volume`
  height 340 -> 325 to match it, `make.sh` slices after the export. All its
  checks pass; the tray slices to 5 h 13 min, 139 g, no overhang walls.

### 2026-11-28

- Adopted text-to-3d-print's printing features (D-17):
  - `Body.floating_hole` (hole-in-hole, sacrificial layer or plain) and
    `Sketch.teardrop` in `fclib.py` (0.2.0), set by a `[features]`
    table in the template's `freecad-project.toml`;
  - `print_check.py` counts the steps, measures a ceiling by its
    opening, and knows membranes;
  - `references/printable-features.md` holds the helpers and the rest of
    its rules; NOTICE credits it.
- Fixed `slice_check.py` for a relative out folder.
- The mic-stand: fctools 0.2.0 and a `[features]` table (all on; its
  build uses no helper yet). All its checks pass, slices unchanged.
- `tests/run.sh`: the features on, off and as membranes, from
  `tests/fixtures/print_features.py`, plus a slice of them. All pass.

- Heat-set inserts (D-18): `fctools/inserts.toml`, `fclib.insert_rows`
  and `Body.insert_hole` (fclib 0.3.0), a project's `[inserts]` table,
  docs in `printable-features.md`; tests from `tests/fixtures/inserts.py`.

## Next

- From text-to-3d-print, still to adopt: corner reliefs and nut traps as
  helpers, and test prints that write measured fits back into `[print]`
  and `[inserts]`.

- The user's usual printer, nozzle and material, for the default
  `freecad-project.toml` (D-4, open). Known now from their OrcaSlicer
  project: "Vorbot", a Voron 2.4 350 (bed 350 x 350 x 325), 0.4 nozzle,
  0.20 mm Standard, PLA and PETG.
- Try the skill on paperpod-mini's case, to see what a larger model needs
  (the mic-stand, built with it, is the first real project).
- Optional: a colour step (`style.py`, as in paperpod-mini) in the
  template's `make.sh`.
