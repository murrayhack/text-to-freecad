#!/bin/sh
# Runs a Python script under FreeCAD, headless, with its arguments, and
# exits with the script's status.
#
#   sh run.sh script.py [args...]          freecadcmd (no window)
#   sh run.sh --gui script.py [args...]    FreeCAD's window, for colours and
#                                          pictures; the script closes it
#
# Why not `freecadcmd script.py args`: freecadcmd opens every extra argument
# as a file, and a script that raises exits 0. Run through runpy, sys.argv is
# the script's own and an exception exits 1. Output loses freecadcmd's \r.
#
# FREECADCMD and FREECAD override where the two programs are found.
set -eu

GUI=0
if [ "${1:-}" = "--gui" ]; then GUI=1; shift; fi
[ $# -ge 1 ] || { echo "usage: run.sh [--gui] script.py [args...]" >&2; exit 2; }

find_cmd() {
  for c in "$@"; do
    case $c in
      /*) [ -x "$c" ] && { echo "$c"; return 0; } ;;
      *) command -v "$c" >/dev/null 2>&1 && { command -v "$c"; return 0; } ;;
    esac
  done
  return 1
}

if [ $GUI = 1 ]; then
  CMD=${FREECAD:-$(find_cmd /Applications/FreeCAD.app/Contents/MacOS/FreeCAD \
    freecad FreeCAD freecad-daily)} || { echo "FreeCAD not found: set FREECAD" >&2; exit 2; }
else
  CMD=${FREECADCMD:-$(find_cmd \
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
    freecadcmd FreeCADCmd freecadcmd-daily)} || { echo "freecadcmd not found: set FREECADCMD" >&2; exit 2; }
fi

SCRIPT=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
# The arguments travel in the environment, separated by the unit separator,
# so spaces and quotes in them survive.
US=$(printf '\037')
FCLIB_ARGS=""
for a in "$@"; do FCLIB_ARGS="$FCLIB_ARGS$a$US"; done
FCLIB_HERE=$(cd "$(dirname "$0")" && pwd)
export FCLIB_ARGS FCLIB_SCRIPT="$SCRIPT" FCLIB_HERE

PY='import os, sys, runpy
s = os.environ["FCLIB_SCRIPT"]
sys.argv = [s] + os.environ["FCLIB_ARGS"].split("\037")[:-1]
sys.path.insert(0, os.path.dirname(s))
sys.path.insert(1, os.environ["FCLIB_HERE"])
runpy.run_path(s, run_name="__main__")'

if [ $GUI = 1 ]; then
  # The window's own output is noise; the script reports through FCLIB_LOG.
  FCLIB_LOG=${TMPDIR:-/tmp}/fclib_gui_$$.log
  export FCLIB_LOG
  rm -f "$FCLIB_LOG"
  # Any error, even an import before the script reaches fclib.gui_run, is
  # logged and closes the window: a window left open hangs this command.
  cat > "${FCLIB_LOG}.py" <<'EOF2'
import os, sys, runpy, traceback
s = os.environ["FCLIB_SCRIPT"]
sys.argv = [s] + os.environ["FCLIB_ARGS"].split("\037")[:-1]
sys.path.insert(0, os.path.dirname(s))
sys.path.insert(1, os.environ["FCLIB_HERE"])
try:
    runpy.run_path(s, run_name="__main__")
except BaseException:
    with open(os.environ["FCLIB_LOG"], "w") as f:
        f.write(traceback.format_exc())
    import FreeCAD, FreeCADGui
    for name in list(FreeCAD.listDocuments()):
        FreeCAD.closeDocument(name)
    from PySide import QtCore
    QtCore.QTimer.singleShot(200, FreeCADGui.getMainWindow().close)
EOF2
  "$CMD" "${FCLIB_LOG}.py" >/dev/null 2>&1 || true
  rm -f "${FCLIB_LOG}.py"
  [ -f "$FCLIB_LOG" ] || { echo "the script left no log: FreeCAD closed before it finished" >&2; exit 1; }
  cat "$FCLIB_LOG"
  status=$(tail -n 1 "$FCLIB_LOG")
  rm -f "$FCLIB_LOG"
  [ "$status" = "ok" ] || exit 1
  exit 0
fi

# Keep the script's status through the pipe that strips \r.
set +e
# OpenCASCADE's STEP writer prints coloured banners; they say nothing.
ESC=$(printf '\033')
{ "$CMD" -c "$PY" 2>&1; echo "$?" > "${TMPDIR:-/tmp}/fclib_status_$$"; } | tr '\r' '\n' | grep -v -e "$ESC" -e '^\*\*\*\*' -e '^saving\.\.\.' | grep -v -E '^[[:space:]]*$|^FreeCAD [0-9]|^\(C\) [0-9]{4}|licensed under the terms|^Recompute\.\.\.|^Importing project files|^Postprocessing\.\.\.|^[[:space:]]*\([0-9]+ %\)'
status=$(cat "${TMPDIR:-/tmp}/fclib_status_$$" 2>/dev/null || echo 1)
rm -f "${TMPDIR:-/tmp}/fclib_status_$$"
exit "$status"
