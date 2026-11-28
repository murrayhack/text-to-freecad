# AGENTS.md

Guidance for coding agents working in this repository. [DECISIONS.md](DECISIONS.md)
holds every decision made so far and [TASKS.md](TASKS.md) the work done and
what is next. This file covers what they do not: what the repository is,
where things live, and how work gets verified.

## What this is

**text-to-freecad** is an agent skill, `freecad`, for designing parametric
FreeCAD 1.1 models: PartDesign bodies of fully constrained sketches, every
dimension an expression on a spreadsheet, built headless from Python and
checked after every change, with 3D printing designed in when the project
asks for it. It is its own project, not a fork of
[text-to-cad](https://github.com/earthtojake/text-to-cad) (D-1); its method
(a task table, a check loop, a hand-off) comes from there, and its FreeCAD
practice from the BMO case in paperpod-mini (D-3).

## Where things live

```
skills/freecad/           the product: what an agent loads
  SKILL.md                the entry point, under 500 lines
  references/*.md         one level deep, read when SKILL.md sends the agent there
  scripts/                fclib.py and the FreeCAD scripts; new_project.py copies them into projects
  templates/project/      what new_project.py lays out
examples/<name>/          projects made with the skill: each one's make.sh is a test
tests/                    checks that the checks fail when they should
.claude-plugin/           the Claude Code plugin and marketplace manifests
text-to-cad/              upstream, read-only reference, git-ignored
```

## Where verification happens

Everything here runs on the Mac with FreeCAD installed
(`/Applications/FreeCAD.app`, 1.1.4 at the time of writing):

- `sh tests/run.sh`: refreshes every example's `fctools/` from
  `skills/freecad/scripts`, runs each example's `make.sh`, and runs the
  planted-failure tests in `tests/`. Run it after any change to
  `skills/freecad/scripts/` or the templates.
- `run.sh --gui` opens FreeCAD's window for a second or two (snapshots,
  colours). Never touch a FreeCAD process this repository did not start:
  the person often has FreeCAD open.

A model that builds and passes its checks says nothing about whether the
printed part fits the real thing. Values marked ASSUMED, fits and inserts
are unverified until the person prints them; say so.

## Writing the skill

The rules come from text-to-cad's guide to writing a skill, kept because
they work:

- **SKILL.md** opens with what the outcome is, then a "Start with the task"
  table. Everything an agent needs on most runs is in SKILL.md; the rest is
  a reference, one level deep. Under 500 lines.
- **The description** (frontmatter) leads with the words a person would
  use, says what it covers and what it is not, in about 300-450 characters.
- **Check each change** is the heart of it: every kind of change has a check
  an agent can run, and a check is trusted once it has been seen to fail.
- **Show the real command and its real output**, not a paraphrase. A number
  comes from a source: a measurement, a datasheet, a standard, a test print.
- **Method only where a capable model would not reach it alone**, and from
  evidence (a check that failed, a model that broke). Leave out general
  engineering advice a model already knows.
- Say a rule once, in one place.
- When a change alters what an agent does, record the old and the new
  behaviour in DECISIONS.md.

Projects copy the scripts (`fctools/`, D-5): a change to
`skills/freecad/scripts/` reaches a project only through
`new_project.py DIR --update`. Bump `VERSION` in `fclib.py` when a script's
behaviour changes, and the same version in `.claude-plugin/plugin.json` and
`marketplace.json` with any change to the skill: Claude Code updates an
installed plugin only when its version changes.

## FreeCAD facts worth knowing

Each was found the hard way; the skill's references explain them.

- `freecadcmd script.py` exits 0 when the script raises, and opens extra
  arguments as files: run scripts through `scripts/run.sh` (D-6).
- A failed recompute keeps the last good shape: never measure after one.
- A fillet or chamfer feature names its edges, and a resize can break it;
  radii go in sketches (D-7).
- Spreadsheet aliases that look like units (`W`, `H`, `T`) are refused.
- A model built headless saves every object hidden; `fclib` shows the
  finished ones before saving.

## Documentation to keep current

Every decision and every completed task goes on record, in the same change
as the work, not afterwards.

- **`DECISIONS.md`** is the register of every decision, open choice and
  rejected option, each with an ID, a date, who decided it and a status.
  - A new decision gets the next free ID, a row in the index and an entry.
  - When a decision is overruled, **never delete or rewrite it.** Set its
    status to "Superseded by D-n", and have the new entry say "Supersedes
    D-m". The history of changed minds is the point.
  - Record Claude's suggestions that the user did not adopt as superseded
    or rejected too, so they are not proposed again without a new reason.
- **`TASKS.md`** is the log of completed work: dated, newest last, each item
  saying where the result lives (commit, file, or a change outside the
  repo). Changes made to the user's machine outside this repository belong
  there too. Keep its "Next" section current.

## Git

Commit subjects are imperative and under 50 characters. This is a vibe-coded
project: commits and PR bodies keep Claude's `Co-Authored-By` and Claude
Code footers (D-12).

## Licence

GPL-3.0-or-later (D-13). Anything added from another project keeps its
notice in `NOTICE`; only GPL-compatible sources (MIT, BSD, Apache-2.0,
LGPL, GPL) may be copied in.
