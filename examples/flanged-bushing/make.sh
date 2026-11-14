#!/bin/sh
# Builds flanged_bushing.FCStd, checks it, and exports its parts:
#
#   sh make.sh
#
# 1. build.py writes the model (fully constrained, or it is not written)
# 2. fctools/check_model.py: recompute, sketches, solids, driven dimensions
# 3. check.py: this model's design intent
# 4. fctools/print_check.py, when freecad-project.toml has a [print] table
# 5. fctools/export.py: STEP, and STL and 3MF laid out as each part prints
# 6. fctools/slice_check.py, when freecad-project.toml has a [slicer] table:
#    each part sliced in OrcaSlicer with the person's own profile
# Any step that fails stops the rest: nothing is exported from a model
# that failed a check.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
T="$HERE/fctools"
MODEL="$HERE/flanged_bushing.FCStd"

sh "$T/run.sh" "$HERE/build.py" "$MODEL"
sh "$T/run.sh" "$T/check_model.py" "$MODEL"
sh "$T/run.sh" "$HERE/check.py" "$MODEL"
if grep -q '^\[print\]' "$HERE/freecad-project.toml" 2>/dev/null; then
  sh "$T/run.sh" "$T/print_check.py" "$MODEL"
fi
sh "$T/run.sh" "$T/export.py" "$MODEL" "$HERE/out" --formats step,stl,3mf --laid-out
if grep -q '^\[slicer\]' "$HERE/freecad-project.toml" 2>/dev/null; then
  sh "$T/run.sh" "$T/slice_check.py" "$HERE/out" --profile "$HERE/freecad-project.toml"
fi
rm -f "$HERE"/*.FCBak
