"""Starts a FreeCAD model project, or refreshes its tools. Plain Python 3,
no FreeCAD needed:

    python3 new_project.py DIR --name NAME [--print [PRINTER]] [--material M]
        [--slicer PROJECT.3mf [--filament N]]
    python3 new_project.py DIR --update
    python3 new_project.py DIR --slicer PROJECT.3mf [--filament N]

DIR gets dims.py, build.py, check.py, make.sh and README.md from the
skill's templates (a rounded plate with four holes, to replace), and
fctools/: this skill's scripts, copied, so the project builds without the
skill installed. --print adds freecad-project.toml with a [print] table,
for that printer and material (PLA unless --material says otherwise);
set its build volume and limits from what the person said.
--slicer copies an OrcaSlicer project the person saved with their printer,
process and filament (its model does not matter) into DIR/slicer/, and
adds a [slicer] table naming it, so fctools/slice_check.py slices with it.
A new freecad-project.toml takes its printer, nozzle, layer height, build
volume, material (of filament N, default 1) and supports from it; an
existing one is left alone, and what it should agree on is printed.
--update replaces fctools/ only, and leaves the project's files alone.
An existing file is never overwritten.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys

import slice_check

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "..", "templates", "project")
TOOLS = ["fclib.py", "run.sh", "check_model.py", "print_check.py",
         "export.py", "snapshot.py", "slice_check.py", "inserts.toml"]


def version():
    for line in open(os.path.join(HERE, "fclib.py")):
        if line.startswith("VERSION"):
            return line.split("=")[1].strip().strip('"')
    return "unknown"


def copy_tools(dest):
    tools = os.path.join(dest, "fctools")
    os.makedirs(tools, exist_ok=True)
    for name in TOOLS:
        shutil.copy2(os.path.join(HERE, name), os.path.join(tools, name))
    with open(os.path.join(tools, "VERSION"), "w") as f:
        f.write(version() + "\n")
    print(f"fctools {version()} -> {tools}")


def from_slicer(text, p, filament):
    """A new freecad-project.toml's [print] values, from the project."""
    kind = p["filaments"][filament - 1][1] if p["filaments"] else "PLA"
    bed = ", ".join(f"{v:g}" for v in p["bed"])
    for key, value in (("printer", f'"{p["printer"]}"'),
                       ("nozzle", f'{p["nozzle"]:g}'),
                       ("layer_height", f'{p["layer_height"]:g}'),
                       ("material", f'"{kind}"'),
                       ("build_volume", f"[{bed}]"),
                       ("supports", str(p["supports"]).lower())):
        text = re.sub(rf"^{key} = [^#\n]*?(\s*#|$)",
                      lambda m: (f"{key} = {value}".ljust(32) + "#"
                                 if m.group(1).strip() else
                                 f"{key} = {value}"),
                      text, count=1, flags=re.M)
    return text


def add_slicer(dest, project, filament, wrote_toml):
    s, saved_by = slice_check.read_project(project)
    p = slice_check.summary(s)
    folder = os.path.join(dest, "slicer")
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(project)
    target = os.path.join(folder, name)
    if os.path.abspath(project) != os.path.abspath(target):
        shutil.copy2(project, target)
        print("copied", target)
    toml = os.path.join(dest, "freecad-project.toml")
    text = open(toml).read() if os.path.exists(toml) else ""
    if wrote_toml:
        text = from_slicer(text, p, filament)
    # The template's commented-out example gives way to the real table.
    text = re.sub(r"^# \[slicer\]\n(?:# .*\n?)*", "", text, flags=re.M)
    if re.search(r"^\[slicer\]", text, flags=re.M):
        print(f"kept the [slicer] table in {toml}: point its project at "
              f"slicer/{name}")
    else:
        text = text.rstrip("\n") + (
            f'\n\n# The OrcaSlicer project whose printer, process and '
            f'filament\n# fctools/slice_check.py slices with (its model is '
            f'not used).\n[slicer]\nproject = "slicer/{name}"\n'
            f"filament = {filament}                    # 1-based, of the "
            f"project's filaments\n")
    with open(toml, "w") as f:
        f.write(text)
    print(f"{toml}: [slicer] {name}, saved by OrcaSlicer {saved_by}")
    print(f"  {p['printer']} / {p['process']} / "
          f"{p['filaments'][filament - 1][0] if p['filaments'] else '?'}")
    if not wrote_toml:
        print("  [print] must agree: nozzle", f"{p['nozzle']:g},",
              f"layer_height {p['layer_height']:g}, build_volume within",
              "x".join(f"{v:g}" for v in p["bed"]) + ",", "material",
              p["filaments"][filament - 1][1] if p["filaments"] else "?",
              "(slice_check.py fails until it does)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--name")
    ap.add_argument("--print", nargs="?", const="", dest="printer")
    ap.add_argument("--material", default="PLA")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--slicer")
    ap.add_argument("--filament", type=int, default=1)
    a = ap.parse_args()
    dest = os.path.abspath(a.dir)

    if a.slicer and not a.name and not a.update:
        add_slicer(dest, a.slicer, a.filament, wrote_toml=False)
        return
    if a.update:
        if not os.path.isdir(os.path.join(dest, "fctools")):
            sys.exit(f"{dest} has no fctools/: start it without --update")
        copy_tools(dest)
        return
    if not a.name:
        sys.exit("--name is required for a new project")

    os.makedirs(dest, exist_ok=True)
    names = ["dims.py", "build.py", "check.py", "make.sh", "README.md"]
    if a.printer is not None or a.slicer:
        names.append("freecad-project.toml")
    wrote_toml = False
    for name in names:
        target = os.path.join(dest, name)
        if os.path.exists(target):
            print(f"kept {target}: it exists")
            continue
        text = open(os.path.join(TEMPLATES, name)).read()
        text = text.replace("__NAME__", a.name)
        text = text.replace("__PRINTER__", a.printer or "not named")
        text = text.replace('material = "PLA"', f'material = "{a.material}"')
        with open(target, "w") as f:
            f.write(text)
        print("wrote", target)
        wrote_toml = wrote_toml or name == "freecad-project.toml"
    copy_tools(dest)
    if a.slicer:
        add_slicer(dest, a.slicer, a.filament, wrote_toml)


main()
