#!/bin/sh
# The repository's tests:
#
#   sh tests/run.sh
#
# 1. Planted failures: each check must fail on what it guards against.
# 2. Every example: fctools/ refreshed from skills/freecad/scripts, then
#    its make.sh, which builds, checks and exports it.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TOOLS="$ROOT/skills/freecad/scripts"
RUN="sh $TOOLS/run.sh"
FIX="$ROOT/tests/fixtures"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
failures=0

expect() {   # expect NAME STATUS PATTERN -- command...
  name=$1 want=$2 pattern=$3; shift 4
  out=$("$@" 2>&1); got=$?
  if [ "$got" = "$want" ] && printf '%s\n' "$out" | grep -q -E "$pattern"; then
    echo "ok   $name"
  else
    echo "FAIL $name: exit $got (wanted $want), pattern '$pattern'"
    printf '%s\n' "$out" | tail -15 | sed 's/^/     /'
    failures=$((failures + 1))
  fi
}

echo "== planted failures"
expect "save refuses an unconstrained sketch" 1 "not fully constrained" -- \
  $RUN "$FIX/unconstrained.py" "$TMP/loose.FCStd"
[ -f "$TMP/loose.FCStd" ] && { echo "FAIL save wrote the unconstrained model"; failures=$((failures + 1)); }

python3 "$TOOLS/new_project.py" "$TMP/plate" --name plate >/dev/null
$RUN "$TMP/plate/build.py" "$TMP/plate/plate.FCStd" >/dev/null
expect "check_model passes the template" 0 "^PASS$" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/plate/plate.FCStd" --resize WIDTH=90
$RUN "$FIX/loosen.py" "$TMP/plate/plate.FCStd" "$TMP/loose_plate.FCStd" >/dev/null
expect "check_model fails a free circle" 1 "sketch holes - 3 degrees of freedom" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/loose_plate.FCStd"
expect "check_model fails a failed recompute" 1 "FAIL recompute.*outline" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/loose_plate.FCStd"
expect "check_model: a missing file is not checked" 3 "NOT CHECKED" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/missing.FCStd"

mkdir -p "$TMP/print"
$RUN "$FIX/bad_print.py" "$TMP/print/bad.FCStd" >/dev/null
printf '[print]\nnozzle = 0.4\nbuild_volume = [256, 256, 256]\n' > "$TMP/print/freecad-project.toml"
expect "print_check fails ceilings" 1 "FAIL tee: overhang .* ceiling" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd"
expect "print_check warns a small horizontal hole" 1 "WARN tee: overhang .* small hole" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd"
expect "print_check fails a 0.3 mm fin" 1 "FAIL fin: wall .* 0.3 mm thick" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd"
expect "print_check ranks the T upside down first" 0 "tee up -z: overhang 0 mm2" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd" --part tee --candidates
printf '[parts.tee]\nup = "-z"\n' >> "$TMP/print/freecad-project.toml"
expect "print_check passes the T upside down" 0 "^OK" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd" --part tee
rm "$TMP/print/freecad-project.toml"
expect "print_check without a profile is not checked" 3 "NOT CHECKED" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd"

echo "== examples"
for mk in "$ROOT"/examples/*/make.sh; do
  [ -f "$mk" ] || continue
  dir=$(dirname "$mk")
  python3 "$TOOLS/new_project.py" "$dir" --update >/dev/null
  expect "$(basename "$dir")" 0 "wrote .*/out/" -- sh "$mk"
done

echo
if [ $failures = 0 ]; then echo "all tests passed"; else echo "$failures test(s) failed"; exit 1; fi
