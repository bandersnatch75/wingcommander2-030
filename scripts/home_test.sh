#!/bin/bash
# FLIGHT of mission $1 with -DHOME_DEMO : memory $3e0 and a screenshot every STEP VBLs up to $2
source "$(dirname "$0")/hatari-common.sh"
S=$1; MAX=$2; STEP=${STEP:-200}; OUT=$ROOT/shots/home$S; rm -rf $OUT; mkdir -p $OUT
"$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -quiet -DCAMP_CHILD=1 -DCAMP_MISSION=$((10#${S:0:2} * 256 + ${S:2:1})) -DHOME_DEMO=1 -DNO_SOUND=1 $OPTS -I "$ROOT/src" \
  -I "$ROOT/build/data" -o "$ROOT/build/campaign/hd/H$S.PRG" "$ROOT/src/fly.s" || exit 1
T=$OUT/t; mkdir -p $T; : > $T/i.ini
for ((v=STEP; v<=MAX; v+=STEP)); do
  printf "m \$3e0-\$400\n${EXTRA_M}screenshot %s\n" "$OUT/$v.png" > $T/$v.ini
  echo "b VBL = $v :once :quiet :trace :file $T/$v.ini" >> $T/i.ini
done
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" ${HATARI_OPTS[*]/$ROOT\/emu\/hd/$ROOT/build/campaign/hd} --sound off --fast-forward on \
  --parse $T/i.ini --run-vbls $((MAX + 3)) --auto "C:\\H$S.PRG" > $T/log.txt 2>&1
grep -a -E "^000003E0:" $T/log.txt | cut -c1-58 > $OUT/mem.txt
rm -f "$ROOT/build/campaign/hd/H$S.PRG"
