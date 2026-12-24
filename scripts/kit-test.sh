#!/bin/bash
# Prepares this project's folder of the shared test kit for a real machine (~/Projets/kit-test/WC2, made again with the
# whole kit by ~/Projets/kit-test.sh WC2 ; docs/hardware-tests.md) : the programs of the tests in progress (PRGS), TESTS.TXT
# (CR/LF), README.TXT, VERSION.TXT (the kit's label KIT_ID, md5, git version). No data of the copy : the game itself is
# tested from the release's zip and the player's GOG copy.
# Usage: scripts/kit-test.sh [FOLDER]
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/../kit-test/WC2}"
# only the tests in progress (the shared kit's rule) : the sampler's cost, alone and with the OPL2, tests S ; none of them reads the copy's data
PRGS="${PRGS:-SAMPB16 SAMPB24 SAMPB16L SAMPB24P OSAMB13 OSAMB16}"
make -C "$ROOT" -s || exit 1
rm -rf "$OUT"; mkdir -p "$OUT"
for p in $PRGS; do cp "$ROOT/build/tests/$p.PRG" "$OUT/" || exit 1; done
sed 's/$/\r/' "$ROOT/docs/hardware-tests.md" > "$OUT/TESTS.TXT"
[ -f "$ROOT/readme.txt" ] && sed 's/$/\r/' "$ROOT/readme.txt" > "$OUT/README.TXT"
( cd "$OUT" && { [ -n "$KIT_ID" ] && echo "$KIT_ID"; md5 -r *.PRG; git -C "$ROOT" describe --tags --always --dirty 2>/dev/null || echo "(no commit)"; } > VERSION.TXT )
ls "$OUT"; du -sh "$OUT"
