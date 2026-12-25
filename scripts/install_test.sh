#!/bin/bash
# The installer (src/install.i) against the Python tools : INSTT.PRG (src/inst_t.s) on its own drive build/install/hd (the player's
# WC2.EXE and GAMEDAT\ copied from orig/gog once : data of the copy, never distributed) writes DATA\*.DAT, compared byte for byte with
# what the Python tools write. Usage : scripts/install_test.sh [VBL] (default 3000).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
HD="$ROOT/build/install/hd"; mkdir -p "$HD"
[ -d "$HD/GAMEDAT" ] || cp -R orig/gog/GAMEDAT "$HD/GAMEDAT"
for f in WC2.EXE SO1.EXE SO2.EXE; do [ -f "$HD/$f" ] || cp orig/gog/$f "$HD/"; done
tools/venv/bin/python tools-py/wc/make_insttab.py > /dev/null
tools/venv/bin/python tools-py/wc/make_scenerec.py > /dev/null
tools/venv/bin/python tools-py/wc/make_cmtext.py > /dev/null
tools/bin/vasmm68k_mot -m68030 -Ftos -quiet -I src -I build/data -o "$HD/INSTT.PRG" src/inst_t.s || exit 1
rm -rf "$HD/DATA"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" ${HATARI_OPTS[*]/$ROOT\/emu\/hd/$HD} --sound off --fast-forward on --conout 2 \
  --run-vbls "${1:-6000}" --auto "C:\\INSTT.PRG" 2>&1 | grep -a "INSTT\|GOG"
REF="$ROOT/build/install/ref"; mkdir -p "$REF"
tools/venv/bin/python tools-py/wc/make_music.py "$REF/MUSIC.DAT" > /dev/null
tools/venv/bin/python tools-py/wc/make_cmtext.py dat "$REF/TEXTS.DAT"
for c in 1 2; do CAMPAIGN=$c tools/venv/bin/python tools-py/wc/make_cmtext.py dat "$REF/TEXTS$c.DAT"; done
tools/venv/bin/python tools-py/make_flight.py pieces "$REF"           # (FLIGHT.DAT's pieces the installer makes : NAME.BIN)
bad=0
echo "FLIGHT.DAT :"
tools/venv/bin/python tools-py/wc/cmp_flight.py build/campaign/hd/DATA/FLIGHT.DAT "$HD/DATA/FLIGHT.DAT" | sed 's/^/  /' || bad=1
for n in -1:SCENE.IN -1.r:SCENE.INR 100:FLYSCENE.IN 100.r:FLYSCENE.INR -1c1:SCENE1.IN -1c1.r:SCENE1.INR -1c2:SCENE2.IN -1c2.r:SCENE2.INR; do
  f="build/scene/in/${n%%:*}"; g="$HD/DATA/${n#*:}"
  if cmp -s "$f" "$g"; then echo "${n#*:} : same ($(wc -c < "$f") bytes)"; else echo "${n#*:} : DIFFERS"; cmp "$f" "$g" | head -1; bad=1; fi
done
for f in build/campaign/hd/DATA/CPIT*.DAT; do
  n=$(basename "$f")
  if cmp -s "$f" "$HD/DATA/$n"; then echo "$n : same ($(wc -c < "$f") bytes)"; else echo "$n : DIFFERS"; cmp "$f" "$HD/DATA/$n" | head -1; bad=1; fi
done
for f in "$REF"/*.DAT "$REF"/*.BIN; do
  n=$(basename "$f")
  if cmp -s "$f" "$HD/DATA/$n"; then echo "$n : same ($(wc -c < "$f") bytes)"; else echo "$n : DIFFERS"; cmp "$f" "$HD/DATA/$n" | head -1; bad=1; fi
done
exit $bad
