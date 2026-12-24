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
# BETA\ : the music with samples (tests S8-S12) : the campaign's programs (as the release's : no data of the copy, WC2.PRG = CAMP with the
# sound's choice) and DATA\SAMPLES.DAT (FluidR3's samples, MIT : FLUIDR3.TXT) ; copied over an installed game
if [ -z "$NO_BETA" ]; then
  B="$OUT/BETA"; mkdir -p "$B/DATA"
  "$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -nosym -quiet -DCAMPAIGN=1 -DSND_MENU -I "$ROOT/src" -I "$ROOT/build/data" \
    -o "$B/WC2.PRG" "$ROOT/src/play.s" || exit 1
  "$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -nosym -quiet -DFLIGHT_CHILD=1 -I "$ROOT/src" -I "$ROOT/build/data" \
    -o "$B/FSCENE.PRG" "$ROOT/src/play.s" || exit 1
  for s in "" 8; do "$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -nosym -quiet -DCAMP_CHILD=1 ${s:+-DSCREEN8=1} \
    -I "$ROOT/src" -I "$ROOT/build/data" -o "$B/FLIGHT$s.PRG" "$ROOT/src/fly.s" || exit 1; done
  make -C "$ROOT" -s build/data/SAMPLES.DAT || exit 1
  cp "$ROOT/build/data/SAMPLES.DAT" "$B/DATA/"
  sed 's/$/\r/' "$ROOT/tools/soundfonts/FluidR3_GM.copyright" > "$B/FLUIDR3.TXT"
fi
sed 's/$/\r/' "$ROOT/docs/hardware-tests.md" > "$OUT/TESTS.TXT"
[ -f "$ROOT/readme.txt" ] && sed 's/$/\r/' "$ROOT/readme.txt" > "$OUT/README.TXT"
( cd "$OUT" && { [ -n "$KIT_ID" ] && echo "$KIT_ID"; md5 -r *.PRG BETA/*.PRG BETA/DATA/*.DAT 2>/dev/null; git -C "$ROOT" describe --tags --always --dirty 2>/dev/null || echo "(no commit)"; } > VERSION.TXT )
ls "$OUT"; du -sh "$OUT"
