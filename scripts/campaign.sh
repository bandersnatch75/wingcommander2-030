#!/bin/bash
# The campaign on the Falcon (src/play.s -DCAMPAIGN, CAMP.PRG) : title, menus, scenes, flights. Usage : scripts/campaign.sh : in a window ;
# its own drive (build/campaign/hd : files of the player's copy, never distributed ; the saved games there are kept). CARD=1 : the MT-32
# without the choice ; MIDI=1 : Hatari's MIDI out. The first start converts the player's files (install.i : DATA\MUSIC.DAT).
# scripts/campaign.sh -t SCRIPT NAME [VBLS] : without a window, the keys and clicks of a script (tools-py/wc/check_menus.py : its format,
# its pictures) ; its drive : build/campaign/NAME, emptied of its saved games first ;
# CAMPAIGN=1 : Special Operations 1 (-DCM_CAMPAIGN=1 ; drives build/campaign/hd_c1 or NAME_c1 ; the gameflow's memory : make_scene.py
# with CAMPAIGN=1 ; the flights : FLIGHT.DAT's BASE1, START1 : FLIGHT told the campaign by CAMP) ;
# MISSIONS="010 011" : those missions there, AUTO=n : ended by themselves after n steps (60 ; as F10 ; CODE=n : another end, B0 : 2 the home ship lost, 3 lost, 4 dead, 5 given up) ; FLIGHT_OPTS : FLIGHT.PRG's options (-DMEM_LEFT : the memory left, $3e8 ST-RAM, $3ec any).
cd "$(dirname "$0")/.." || exit 1
D="$PWD/build/campaign"; HDN="$D/hd"; TEST=
[ "$1" = -t ] && { TEST="$2"; HDN="$D/${3:?name}"; VBLS="${4:-6000}"; }
C="${CAMPAIGN:+c$CAMPAIGN}"; [ -n "$C" ] && { HDN="${HDN}_$C"; OPTS="$OPTS -DCM_CAMPAIGN=$CAMPAIGN"; }
mkdir -p "$HDN" || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
for f in WC2.EXE SO1.EXE SO2.EXE; do [ -e "$HDN/$f" ] || cp orig/gog/$f "$HDN/" || exit 1; done   # (CAMP's first start converts them : install.i)
make -s build/data/music.bin build/data/opl_tab.bin build/data/opl.dsp build/data/opl68tab.i build/data/loader.boot || exit 1
MENU=-DSND_MENU; [ -n "$CARD" ] && MENU="-DSND_CARD=$CARD"
if [ -n "$TEST" ]; then
  rm -f "$HDN"/SHOT*.BIN "$HDN/SAVEGAME.WC2" "$HDN/SAVEGAME.SO1"
  rm -f "$HDN/SAVEGAME.SO2"
  [ -n "$SAVE_WC2" ] && cp "$SAVE_WC2" "$HDN/${SAVE_NAME:-SAVEGAME.WC2}"   # (a test's own : so1_transfer_test.sh ; SAVE_NAME : SAVEGAME.SO1 for SO2's)
  mkdir -p "$HDN/DATA"                                          # (the music made by Python : the scripts' timing without the installation ;
  [ -n "$INSTALL" ] && rm -f "$HDN/DATA/MUSIC.DAT" || tools/venv/bin/python tools-py/wc/make_music.py "$HDN/DATA/MUSIC.DAT" > /dev/null  #  INSTALL=1 : CAMP makes it)
  [ -n "$INSTALL" ] && rm -f "$HDN/DATA/TEXTS.DAT" || tools/venv/bin/python tools-py/wc/make_cmtext.py dat "$HDN/DATA/TEXTS.DAT"
  [ -n "$INSTALL" ] && rm -f "$HDN/DATA/TEXTS1.DAT" "$HDN/DATA/TEXTS2.DAT"
  tools/venv/bin/python tools-py/wc/check_menus.py events "$TEST" > "$HDN/CAMPTEST.I" || exit 1
  MENU="-DTRACE=1 -DCM_TEST=1 -I $HDN"
fi
tools/venv/bin/python tools-py/wc/make_cmtext.py > /dev/null || exit 1
[ -n "$CAMPAIGN" ] && { CAMPAIGN=$CAMPAIGN tools/venv/bin/python tools-py/wc/make_cmtext.py > /dev/null || exit 1; }   # (cmtextN.i)
mkdir -p "$HDN/DATA"
for c in 1 2; do                                                # (the Special Operations' texts : the installer's too ; all there, or CAMP installs)
  [ -n "$TEST" ] && [ -n "$INSTALL" ] && continue
  [ -s "$HDN/DATA/TEXTS$c.DAT" ] || CAMPAIGN=$c tools/venv/bin/python tools-py/wc/make_cmtext.py dat "$HDN/DATA/TEXTS$c.DAT" || exit 1
done
tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -DCAMPAIGN=1 $MENU $OPTS -I src -I build/data -L "$HDN.lst" -o "$HDN/CAMP.PRG" src/play.s || exit 1
# (the scenes of the flight, FSCENE.PRG : its memory, scripts/flyscene.sh's ; the missions : tools-py/make_missions.py)
tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -DFLIGHT_CHILD=1 -I src -I build/data -o "$HDN/FSCENE.PRG" src/play.s || exit 1
[ -n "$TEST" ] || [ -s "$HDN/DATA/FLIGHT.DAT" ] || { echo "Preparing the missions (once, ~30 s)..."; SOURCE=x tools/venv/bin/python tools-py/make_missions.py > "$D/missions.txt" || exit 1; }
[ -n "$TEST" ] && [ -n "$MISSIONS" ] && { HDN="build/campaign/${HDN##*/}" SOURCE=x OPTS="-DCAMP_AUTO=${AUTO:-60}${CODE:+ -DCAMP_CODE=$CODE} $FLIGHT_OPTS" tools/venv/bin/python tools-py/make_missions.py -a $MISSIONS || exit 1; }
[ -n "$TEST" ] && [ -n "$INSTALL" ] && rm -f "$HDN/DATA/FLIGHT.DAT" "$HDN/DATA/"CPIT*.DAT   # (INSTALL=1 : CAMP makes them too)
[ -n "$TEST" ] && [ -z "$INSTALL" ] && [ ! -s "$HDN/DATA/FLIGHT.DAT" ] && cp build/campaign/hd/DATA/FLIGHT.DAT build/campaign/hd/DATA/CPIT*.DAT "$HDN/DATA/"  # (else CAMP's installer would make them)
IN=build/scene/in; mkdir -p "$IN"
for N in -1 -1c1 -1c2 100; do for R in "" .r; do             # (the memory of the new game's introduction ; of a mission's script ; the same with a Roland)
  [ -s "$IN/$N$R" ] && continue
  echo "Preparing the memory $N$R (once)..."
  if [ -n "$R" ]; then export BENCH_CFG="v r904 c25 d1"; else unset BENCH_CFG; fi
  CN=; [ "$N" != "${N#*c}" ] && CN="${N#*c}"
  CAMPAIGN=$CN tools/venv/bin/python tools-py/wc/make_scene.py "${N%c*}" "$IN/$N$R" || exit 1
done; done
mkdir -p "$HDN/DATA"; rm -f "$HDN"/SCENE.IN* "$HDN"/FLYSCENE.IN*
if [ -n "$TEST" ] && [ -n "$INSTALL" ]; then rm -f "$HDN/DATA"/SCENE*.IN* "$HDN/DATA"/FLYSCENE.IN*   # (INSTALL=1 : CAMP makes them)
else for c in "" 1 2; do cp "$IN/-1${c:+c$c}" "$HDN/DATA/SCENE$c.IN"; cp "$IN/-1${c:+c$c}.r" "$HDN/DATA/SCENE$c.INR"; done
  cp "$IN/100" "$HDN/DATA/FLYSCENE.IN"; cp "$IN/100.r" "$HDN/DATA/FLYSCENE.INR"; fi
HD="$HDN" source scripts/hatari-common.sh
if [ -n "$TEST" ]; then
  printf "screenshot %s\nm \$3c0-\$3ff\n${EXTRA_M}" "$HDN.png" > "$HDN.ini"
  echo "b VBL = $VBLS :once :quiet :trace :file $HDN.ini" > "$HDN.cmd"
  exec env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound "${SOUND:-off}" --fast-forward on --conout 2 \
    --parse "$HDN.cmd" --run-vbls $((VBLS+5)) --auto 'C:\CAMP.PRG' > "$HDN.log" 2>&1
fi
[ -n "$MIDI" ] && HATARI_OPTS+=(--midi on)
exec "$HATARI" "${HATARI_OPTS[@]}" --zoom 2 --sound-sync on --sound-buffer-size 20 --auto 'C:\CAMP.PRG'
