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

## Next

- The user's usual printer, nozzle and material, for the default
  `freecad-project.toml` (D-4, open).
- Try the skill on a real project of the user's (`~/dev/3dprinting/mic-stand`
  is empty and waiting), and on paperpod-mini's case, to see what a larger
  model needs.
- Optional: a colour step (`style.py`, as in paperpod-mini) in the
  template's `make.sh`.
