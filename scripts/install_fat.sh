#!/bin/bash
# The installer on a real FAT16 disk image, with the Atari side's file system (EmuTOS on IDE) : Hatari's GEMDOS drive (every other
# test) goes through the Mac's file system and hides errors of paths, names, Fseek past the end, a directory full (atari-port-kit
# modules/byod). The image (build/install_fat/d.cdr : data of the copy, never distributed) : the player's copy (WC2.EXE, SO1.EXE,
# SO2.EXE, GAMEDAT\ whole) and INSTT.PRG in AUTO\ ; then DATA\'s files against install_test.sh's references (run it once before).
# Usage : scripts/install_fat.sh   (VBLS=n : the run's length, default 20000)
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
D="$ROOT/build/install_fat"; rm -rf "$D"; mkdir -p "$D"
REF="$ROOT/build/install/ref"
[ -s "$REF/TEXTS.DAT" ] && [ -s build/install/hd/DATA/FLIGHT.DAT ] || { echo "run scripts/install_test.sh once first"; exit 1; }
hdiutil create -quiet -size 128m -type UDTO -layout MBRSPUD -fs "MS-DOS FAT16" -volname WC2FAT "$D/d.cdr" || exit 1
M=$(hdiutil attach -nobrowse "$D/d.cdr" | tail -1 | cut -f3)
mkdir "$M/AUTO" "$M/GAMEDAT"
tools/bin/vasmm68k_mot -m68030 -Ftos -nosym -quiet -I src -I build/data -o "$M/AUTO/INSTT.PRG" src/inst_t.s || { hdiutil detach -quiet "$M"; exit 1; }
cp orig/gog/WC2.EXE orig/gog/SO1.EXE orig/gog/SO2.EXE "$M/"
cp orig/gog/GAMEDAT/* "$M/GAMEDAT/"
dot_clean -m "$M" 2>/dev/null
hdiutil detach -quiet "$M"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" --machine falcon --dsp emu --cpulevel 3 --cpuclock 16 --memsize 14 \
  --monitor rgb --tos "$ROOT/emu/rom/emutos.img" --ide-master "$D/d.cdr" --gemdos-drive skip --confirm-quit off \
  --statusbar off --sound off --fast-forward on --conout 2 $FAT_EXTRA --run-vbls "${VBLS:-20000}" </dev/null > "$D/log" 2>&1
tr '\r' '\n' < "$D/log" | LC_ALL=C sed 's/\x1b[A-Za-z]//g' | grep -a "INSTT\|GOG\|DATA"
M=$(hdiutil attach -nobrowse "$D/d.cdr" | tail -1 | cut -f3)
echo "--- DATA\\ on the disk : $(ls "$M/DATA" | grep -v '^\._' | wc -l | tr -d ' ') files"
bad=0
for f in "$REF"/*.DAT "$REF"/*.BIN; do n=$(basename "$f"); cmp -s "$f" "$M/DATA/$n" || { echo "$n : DIFFERENT or missing"; bad=$((bad+1)); }; done
for f in build/install/hd/DATA/FLIGHT.DAT build/install/hd/DATA/CPIT*.DAT; do n=$(basename "$f"); cmp -s "$f" "$M/DATA/$n" || { echo "$n : DIFFERENT or missing"; bad=$((bad+1)); }; done
for n in -1:SCENE.IN -1.r:SCENE.INR 100:FLYSCENE.IN 100.r:FLYSCENE.INR -1c1:SCENE1.IN -1c1.r:SCENE1.INR -1c2:SCENE2.IN -1c2.r:SCENE2.INR; do
  cmp -s "build/scene/in/${n%%:*}" "$M/DATA/${n#*:}" || { echo "${n#*:} : DIFFERENT or missing"; bad=$((bad+1)); }
done
cmp -s orig/gog/GAMEDAT/FONTS.FNT "$M/GAMEDAT/FONTS.FNT" || { echo "GAMEDAT changed"; bad=$((bad+1)); }
hdiutil detach -quiet "$M"
[ $bad -eq 0 ] && echo "DATA\\ : all identical" || echo "$bad files different"
[ $bad -eq 0 ]
