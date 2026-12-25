#!/bin/bash
# A player's first start, in a window : a clean drive (build/fresh/hd, or FOLDER) holding only the GOG copy (WC2.EXE, SO1.EXE,
# SO2.EXE, GAMEDAT\) and the programs as released (CAMP.PRG with the sound's choice, SO1.PRG, SO2.PRG, FLIGHT.PRG, FLIGHT8.PRG,
# FSCENE.PRG ; PRG=SO1 or SO2 : that one started) ;
# no DATA\ : CAMP's first start converts the copy (install.i), then the opening, the title, the campaign.
# Usage : scripts/fresh.sh [FOLDER]   (KEEP=1 : the drive as it is, DATA\ and saved games kept ; HATARI_EXTRA : more options)
cd "$(dirname "$0")/.." || exit 1
HDN="${1:-$PWD/build/fresh/hd}"
if [ -z "$KEEP" ]; then rm -rf "$HDN"; fi
mkdir -p "$HDN" || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
for f in WC2.EXE SO1.EXE SO2.EXE; do [ -e "$HDN/$f" ] || cp orig/gog/$f "$HDN/" || exit 1; done
make -s build/data/fly.i build/data/opl68tab.i build/data/opl_tab.bin build/data/opl.dsp build/data/loader.boot || exit 1
for c in "" 1 2; do CAMPAIGN=$c tools/venv/bin/python tools-py/wc/make_cmtext.py > /dev/null || exit 1; done
A=(tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -I src -I build/data)
"${A[@]}" -DCAMPAIGN=1 -DSND_MENU -o "$HDN/CAMP.PRG" src/play.s || exit 1
for c in 1 2; do "${A[@]}" -DCAMPAIGN=1 -DSND_MENU -DCM_CAMPAIGN=$c -o "$HDN/SO$c.PRG" src/play.s || exit 1; done
"${A[@]}" -DFLIGHT_CHILD=1 -o "$HDN/FSCENE.PRG" src/play.s || exit 1
"${A[@]}" -DCAMP_CHILD=1 -o "$HDN/FLIGHT.PRG" src/fly.s || exit 1
"${A[@]}" -DCAMP_CHILD=1 -DSCREEN8=1 -o "$HDN/FLIGHT8.PRG" src/fly.s || exit 1
echo "Drive : $HDN" ; ls "$HDN"
HD="$HDN" source scripts/hatari-common.sh
exec "$HATARI" "${HATARI_OPTS[@]}" --zoom 2 --sound-sync on --sound-buffer-size 20 --auto "C:\\${PRG:-CAMP}.PRG"
