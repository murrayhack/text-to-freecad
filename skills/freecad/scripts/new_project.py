"""Starts a FreeCAD model project, or refreshes its tools. Plain Python 3,
no FreeCAD needed:

    python3 new_project.py DIR --name NAME [--print [PRINTER]] [--material M]
    python3 new_project.py DIR --update

DIR gets dims.py, build.py, check.py, make.sh and README.md from the
skill's templates (a rounded plate with four holes, to replace), and
fctools/: this skill's scripts, copied, so the project builds without the
skill installed. --print adds freecad-project.toml with a [print] table,
for that printer and material (PLA unless --material says otherwise);
set its build volume and limits from what the person said.
--update replaces fctools/ only, and leaves the project's files alone.
An existing file is never overwritten.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "..", "templates", "project")
TOOLS = ["fclib.py", "run.sh", "check_model.py", "print_check.py",
         "export.py", "snapshot.py"]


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--name")
    ap.add_argument("--print", nargs="?", const="", dest="printer")
    ap.add_argument("--material", default="PLA")
    ap.add_argument("--update", action="store_true")
    a = ap.parse_args()
    dest = os.path.abspath(a.dir)

    if a.update:
        if not os.path.isdir(os.path.join(dest, "fctools")):
            sys.exit(f"{dest} has no fctools/: start it without --update")
        copy_tools(dest)
        return
    if not a.name:
        sys.exit("--name is required for a new project")

    os.makedirs(dest, exist_ok=True)
    names = ["dims.py", "build.py", "check.py", "make.sh", "README.md"]
    if a.printer is not None:
        names.append("freecad-project.toml")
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
    copy_tools(dest)


main()
