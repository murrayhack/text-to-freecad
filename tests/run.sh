#!/bin/sh
# The repository's tests:
#
#   sh tests/run.sh
#
# 1. Planted failures: each check must fail on what it guards against.
# 2. The slice check, when OrcaSlicer is installed (ORCASLICER, or found).
# 3. Every example: fctools/ refreshed from skills/freecad/scripts, then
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
$RUN "$FIX/skin.py" "$TMP/print/skin.FCStd" 0.3 >/dev/null
expect "print_check warns a flat skin 1.5 layers thick" 0 \
  "WARN block: skin .* 0.3 mm thick .*1.5 layers" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/skin.FCStd" --part block
$RUN "$FIX/skin.py" "$TMP/print/skin.FCStd" 0.1 >/dev/null
expect "print_check fails a flat skin under one layer" 1 \
  "FAIL block: skin .* 0.1 mm thick" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/skin.FCStd" --part block
mkdir -p "$TMP/sup"
cp "$TMP/print/bad.FCStd" "$TMP/sup/"
printf '[print]\nnozzle = 0.4\nbuild_volume = [256, 256, 256]\n[parts.tee]\nsupports = true\n' > "$TMP/sup/freecad-project.toml"
expect "print_check: a part on supports warns its ceilings" 0 \
  "tee: printed with its \+z up, on supports" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/sup/bad.FCStd" --part tee

mkdir -p "$TMP/float"
cp "$TMP/print/freecad-project.toml" "$TMP/float/"
expect "save refuses a pad touching nothing" 1 "lid: 2 solid\\(s\\), not 1: .*z 4.5..6.5, touching nothing" -- \
  $RUN "$FIX/floating.py" "$TMP/float/one.FCStd"
[ -f "$TMP/float/one.FCStd" ] && { echo "FAIL save wrote the floating pad"; failures=$((failures + 1)); }
$RUN "$FIX/floating.py" "$TMP/float/two.FCStd" pieces >/dev/null
expect "check_model passes declared pieces" 0 "PASS body lid - 2 solid" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/float/two.FCStd"
expect "print_check fails a piece above the bed" 1 \
  "FAIL lid: pieces - 1 of 2 .* z 4.5..6.5, touching nothing" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/float/two.FCStd"
$RUN "$FIX/strip_solids.py" "$TMP/float/two.FCStd" "$TMP/float/undeclared.FCStd" >/dev/null
expect "check_model fails undeclared pieces, with where" 1 \
  "FAIL body lid - 2 solid\(s\), not 1.*z 4.5..6.5, touching nothing" -- \
  $RUN "$TOOLS/check_model.py" "$TMP/float/undeclared.FCStd"
expect "print_check says where the stray piece is" 3 \
  "FAIL lid: solids - 2 separate solids.*z 4.5..6.5, touching nothing" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/float/undeclared.FCStd"
$RUN "$FIX/rounded.py" "$TMP/print/rounded.FCStd" >/dev/null
expect "print_check: a bottom-edge round is an overhang" 1 \
  "FAIL block: overhang .* overhang, .* at z 0.0" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/rounded.FCStd"
expect "print_check: the hole beside it is still a small hole" 1 \
  "WARN block: overhang .* small hole" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/rounded.FCStd"
$RUN "$FIX/ledges.py" "$TMP/print/ledges.FCStd" >/dev/null
expect "print_check: a 0.6 mm shelf is a ledge" 0 \
  "WARN short: overhang .* ledge, .* sticking out 0.6 mm" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/ledges.FCStd" --part short
expect "print_check: a 4 mm shelf is an overhang" 1 \
  "FAIL deep: overhang .* ceiling, " -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/ledges.FCStd" --part deep

rm "$TMP/print/freecad-project.toml"
expect "print_check without a profile is not checked" 3 "NOT CHECKED" -- \
  $RUN "$TOOLS/print_check.py" "$TMP/print/bad.FCStd"

echo "== printing features"
F="$TMP/features"
mkdir -p "$F"
PRINT='[print]\nnozzle = 0.4\nlayer_height = 0.2\nbuild_volume = [256, 256, 256]\n'
printf "$PRINT" > "$F/freecad-project.toml"
expect "floating_hole bridges in steps" 0 "block hole2: hole-in-hole, 3 steps of 0.2 mm" -- \
  $RUN "$FIX/print_features.py" "$F/on.FCStd"
expect "print_check counts the steps" 0 "PASS block: overhangs .*12 hole-in-hole step" -- \
  $RUN "$TOOLS/print_check.py" "$F/on.FCStd"
expect "print_check measures a split ceiling's whole opening" 0 "bridge 10.0 mm wide at z 3.0 \(centre \[2.0, 5.0" -- \
  $RUN "$TOOLS/print_check.py" "$F/on.FCStd"
printf "$PRINT[features]\nhole_in_hole = false\n" > "$F/freecad-project.toml"
expect "hole_in_hole off: a sacrificial layer" 0 "a sacrificial layer 0.2 mm thick" -- \
  $RUN "$FIX/print_features.py" "$F/membrane.FCStd"
expect "print_check takes a membrane for one" 0 "sacrificial membranes 0.2 mm thick" -- \
  $RUN "$TOOLS/print_check.py" "$F/membrane.FCStd"
printf "$PRINT[features]\nhole_in_hole = false\nsacrificial_layer = false\nteardrop = false\n" > "$F/freecad-project.toml"
expect "every feature off: plain holes" 0 "block hole: plain" -- \
  $RUN "$FIX/print_features.py" "$F/off.FCStd"
expect "print_check warns a hole starting in mid-air" 0 "hole\(s\) starting on it in mid-air" -- \
  $RUN "$TOOLS/print_check.py" "$F/off.FCStd"
expect "print_check warns the round horizontal hole" 0 "WARN block: overhang .* small hole" -- \
  $RUN "$TOOLS/print_check.py" "$F/off.FCStd"
printf "$PRINT[features]\nteardrops = false\n" > "$F/freecad-project.toml"
expect "an unknown feature is refused" 1 "unknown \[features\] \['teardrops'\]" -- \
  $RUN "$FIX/print_features.py" "$F/typo.FCStd"
rm "$F/freecad-project.toml"
expect "no [print] table: nothing printed, plain holes" 0 "block hole: plain" -- \
  $RUN "$FIX/print_features.py" "$F/none.FCStd"

echo "== inserts"
I="$TMP/inserts"
mkdir -p "$I"
printf "$PRINT" > "$I/freecad-project.toml"
expect "insert_hole: M3 is M3x5.7, maker's hole + compensation" 0 "M3x5.7 insert x 2, hole 4.15 mm, 6.7 deep" -- \
  $RUN "$FIX/inserts.py" "$I/m3.FCStd" M3
expect "insert_hole cuts the hole and its lead-in" 0 "^hole 4.15 deep 6.2" -- \
  $RUN "$FIX/inserts.py" "$I/m3.FCStd" M3
expect "insert_rows finds an alias" 0 "M3x5x4 insert" -- \
  $RUN "$FIX/inserts.py" "$I/voron.FCStd" "m3 voron"
printf "$PRINT[inserts.\"M3x5x5\"]\nthread = \"M3\"\nd1 = 5.0\nd2 = 4.25\nlength = 5.0\nwall = 1.3\nhole = 4.4\ndefault = true\n\n[inserts.\"M4x8.1\"]\nprinted_hole = 5.7\n" > "$I/freecad-project.toml"
expect "a project's own insert is its thread's default" 0 "M3x5x5 insert x 2, hole 4.55 mm, 6 deep" -- \
  $RUN "$FIX/inserts.py" "$I/own.FCStd" M3
expect "printed_hole is drawn as it is" 0 "INSERT_HOLE 5.7 M4x8.1: printed_hole" -- \
  $RUN "$FIX/inserts.py" "$I/tested.FCStd" M4
printf '[inserts."M9"]\nhole = 9\n' > "$I/freecad-project.toml"
expect "a new insert needs every field" 1 "needs every field" -- \
  $RUN "$FIX/inserts.py" "$I/bad.FCStd" M3
rm "$I/freecad-project.toml"
expect "an unknown insert is refused" 1 "no insert 'M7'" -- \
  $RUN "$FIX/inserts.py" "$I/bad.FCStd" M7
expect "not printed: the maker's hole as it is" 0 "INSERT_HOLE 4.0 M3x5.7: maker's hole" -- \
  $RUN "$FIX/inserts.py" "$I/drilled.FCStd" M3

echo "== slicer"
ORCA=${ORCASLICER:-}
for c in /Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer orca-slicer OrcaSlicer; do
  [ -n "$ORCA" ] && break
  command -v "$c" >/dev/null 2>&1 && ORCA=$(command -v "$c")
done
if [ -z "$ORCA" ]; then
  echo "skip slice_check: OrcaSlicer not found (set ORCASLICER)"
else
  S="$TMP/slice"
  mkdir -p "$S/slicer"
  printf '[print]\nnozzle = 0.4\nlayer_height = 0.2\nmaterial = "PLA"\nbuild_volume = [256, 256, 256]\n' > "$S/freecad-project.toml"
  $RUN "$TOOLS/export.py" "$TMP/print/bad.FCStd" "$S/out" --formats 3mf --laid-out >/dev/null
  # A slicer profile from OrcaSlicer's own defaults, on a 256 mm bed: the
  # project Orca writes holds the settings slice_check.py reads.
  (cd "$S/slicer" && "$ORCA" --load-settings "$FIX/orca_machine.json" --slice 0 \
    --export-3mf default.3mf --outputdir "$S/slicer" "$S/out/3MF/tee.3mf" >/dev/null 2>&1)
  expect "slice_check: no [slicer] table is not checked" 3 "NOT CHECKED" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --profile "$S/freecad-project.toml"
  printf '[slicer]\nproject = "slicer/default.3mf"\n' >> "$S/freecad-project.toml"
  expect "slice_check warns the upright T's overhang walls" 0 "WARN tee: overhang wall" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --part tee --profile "$S/freecad-project.toml"
  printf '[parts.tee]\nsupports = true\n' | cat "$S/freecad-project.toml" - > "$S/sup.toml"
  expect "slice_check: [parts] supports slices the T with support" 0 \
    "PASS tee: support - [0-9]+ region\(s\), as \[parts\] supports = true asks" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --part tee --profile "$S/sup.toml"
  [ -f "$S/out/SLICE/tee.gcode" ] || { echo "FAIL slice_check kept no G-code"; failures=$((failures + 1)); }
  sed 's/^nozzle = 0.4/nozzle = 0.6/' "$S/freecad-project.toml" > "$S/wrong.toml"
  expect "slice_check fails a profile that disagrees" 1 "FAIL profile .*nozzle 0.4 mm, \[print\] says 0.6" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --profile "$S/wrong.toml"
  $RUN "$TOOLS/export.py" "$F/on.FCStd" "$S/out" --formats 3mf --laid-out >/dev/null
  expect "slice_check slices the features, from a relative folder" 0 "PASS block: sliced" -- \
    sh -c "cd '$S' && $RUN '$TOOLS/slice_check.py' out --part block --profile freecad-project.toml"
  expect "slice_check: hole-in-hole steps do not start in mid-air" 0 "WARN block: overhang wall" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --part block --profile "$S/freecad-project.toml"
  python3 "$FIX/two_plates.py" "$S/slicer/default.3mf" "$S/slicer/plates.3mf"
  sed 's#slicer/default.3mf#slicer/plates.3mf#' "$S/freecad-project.toml" > "$S/plates.toml"
  expect "slice_check takes a project of several plates" 0 "PASS block: sliced" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --part block --profile "$S/plates.toml"
  $RUN "$TOOLS/export.py" "$TMP/float/two.FCStd" "$S/out" --formats 3mf --laid-out >/dev/null
  expect "slice_check fails a piece starting in mid-air" 1 "FAIL lid: starts in mid-air - z 4.[6-8]" -- \
    $RUN "$TOOLS/slice_check.py" "$S/out" --part lid --profile "$S/freecad-project.toml"
fi

echo "== examples"
for mk in "$ROOT"/examples/*/make.sh; do
  [ -f "$mk" ] || continue
  dir=$(dirname "$mk")
  python3 "$TOOLS/new_project.py" "$dir" --update >/dev/null
  expect "$(basename "$dir")" 0 "wrote .*/out/" -- sh "$mk"
done

echo
if [ $failures = 0 ]; then echo "all tests passed"; else echo "$failures test(s) failed"; exit 1; fi
