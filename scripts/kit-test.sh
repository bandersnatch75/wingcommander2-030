#!/bin/bash
# Prepares the test kit for a real machine (docs/hardware-tests.md) in kit-test/ (or FOLDER), in
# the release's layout (FRAMEWORK.md section 10): on top the program, its test variants, the
# tools, README.TXT, TESTS.TXT (the list of tests, CR/LF) and VERSION.TXT (md5 + git version);
# in DATA\ the data of emu/hd/DATA/ but the player's files (NO_KIT: high scores, saves: the kit
# starts from the defaults). A project still flat (emu/hd/*.DAT, the template's demo): flat.
# Usage: scripts/kit-test.sh [FOLDER]   (GAME, MAIN_SRC: the program and its source)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/kit-test}"
GAME="${GAME:-DEMO}"; MAIN_SRC="${MAIN_SRC:-demo.s}"
NO_KIT="${NO_KIT:-HISCORE.DAT *.SAV}"
make -C "$ROOT" -s || exit 1
VFLAGS="$(printf 'kit-vflags:\n\t@echo $(VFLAGS)\n' | make -C "$ROOT" -s --no-print-directory -f Makefile -f - kit-vflags)"   # (the Makefile's)
VASM="$ROOT/tools/bin/vasmm68k_mot $VFLAGS"
rm -rf "$OUT"; mkdir -p "$OUT"
cp "$ROOT/build/$GAME.PRG" "$ROOT/build/tests/BANCMEM.PRG" "$ROOT/build/tests/RASTEST.PRG" "$OUT/"
# name: options (variants of the main program for the real machine), e.g.
#   "FPS1:-DLEVEL_ONLY=1 -DAUTOTEST=1 -DSHOW_FPS" (the busiest place, the frame rate on screen:
#   FRAMEWORK.md section 9)
VARIANTS=(
)
for v in "${VARIANTS[@]}"; do
  # shellcheck disable=SC2086
  (cd "$ROOT" && $VASM ${v#*:} -o "$OUT/${v%%:*}.PRG" "src/$MAIN_SRC") || exit 1
done
if [ -d "$ROOT/emu/hd/DATA" ]; then
  mkdir -p "$OUT/DATA"
  cp "$ROOT"/emu/hd/DATA/* "$OUT/DATA/"
  for f in $NO_KIT; do rm -f "$OUT/DATA/"$f; done
else
  cp "$ROOT"/emu/hd/*.DAT "$OUT/" 2>/dev/null
  for f in $NO_KIT; do rm -f "$OUT/"$f; done
fi
sed 's/$/\r/' "$ROOT/docs/hardware-tests.md" > "$OUT/TESTS.TXT"
[ -f "$ROOT/readme.txt" ] && sed 's/$/\r/' "$ROOT/readme.txt" > "$OUT/README.TXT"
( cd "$OUT" && md5 -r *.PRG > VERSION.TXT; git -C "$ROOT" describe --tags --always --dirty >> VERSION.TXT 2>/dev/null || echo "(no commit)" >> VERSION.TXT )
ls "$OUT"; [ -d "$OUT/DATA" ] && echo "DATA: $(ls "$OUT/DATA" | wc -l | tr -d ' ') files"; du -sh "$OUT"
