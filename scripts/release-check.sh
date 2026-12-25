#!/bin/bash
# Before every release : the release's programs run under Hatari in the 4 key configurations (Falcon 16 MHz / 68030 32 MHz +
# fast RAM, RGB / VGA) and the TT. A drive with the GOG copy (orig/gog) and the release folder's programs : first the installer
# (Falcon 16 MHz RGB, its DATA\ then shared), then in each configuration, no key : the sound's choice (10 s), the opening, the
# title (SO1.PRG and SO2.PRG too, Falcon 16 MHz RGB : so1-f16, so2-f16) ; then a flight : the first mission (FLIGHT.PRG / FLIGHT8.PRG's code with -DCAMP_MISSION : its start without CAMP).
# Captures every STEP VBLs, one contact sheet per configuration in shots/rcheck/. Look at them all. (32 MHz + fast RAM :
# Hatari's captures may show a stale frame : a doubt is checked with breakpoints, not with a capture.)
# Usage : scripts/release-check.sh [RELEASE_FOLDER]   (default : build/release/WC2 ; ONLY=name : one configuration)
cd "$(dirname "$0")/.." || exit 1
ROOT="$PWD"
REL="${1:-$ROOT/build/release/WC2}"
V0="${V0:-300}"; N="${N:-12}"; STEP="${STEP:-400}"
OUT="$ROOT/shots/rcheck"; mkdir -p "$OUT"; [ -z "$ONLY" ] && rm -f "$OUT"/*.png
T="$ROOT/build/rcheck"; HDN="$T/hd"
if [ ! -s "$HDN/DATA/SCENE2.INR" ]; then
  rm -rf "$T"; mkdir -p "$HDN"
  cp -Rc orig/gog/GAMEDAT "$HDN/" && cp orig/gog/WC2.EXE orig/gog/SO1.EXE orig/gog/SO2.EXE "$HDN/" || exit 1
  cp "$REL"/*.PRG "$HDN/" || exit 1
  [ -d "$REL/DATA" ] && { mkdir -p "$HDN/DATA"; cp "$REL"/DATA/* "$HDN/DATA/"; }   # (SAMPLES.DAT : the DATA\ of the zip)
  echo "== install (Falcon 16 MHz, RGB)"
  s=$(date +%s)
  HD="$HDN" scripts/series.sh WC2.PRG 9000 1 1 "$T/install" > /dev/null || { echo "   FAILED : install" >&2; exit 1; }
  echo "   $(ls "$HDN/DATA" | wc -l | tr -d ' ') files in DATA, $(( $(date +%s) - s )) s"
  cp "$T/install/v9000.png" "$OUT/install.png"
else
  cp "$REL"/*.PRG "$HDN/" || exit 1
fi
A=(tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -DCAMP_CHILD=1 -DCAMP_MISSION=256 -I src -I build/data)
"${A[@]}" -o "$HDN/F010.PRG" src/fly.s || exit 1
"${A[@]}" -DSCREEN8=1 -o "$HDN/F010T.PRG" src/fly.s || exit 1
CONFIGS=("f16-rgb|||F010" "f16-vga|MONITOR=vga||F010"
         "f32fast-rgb|CPUCLOCK=32|--ttram 64 --addr24 off|F010"
         "f32fast-vga|MONITOR=vga CPUCLOCK=32|--ttram 64 --addr24 off|F010"
         "tt-vga|MACHINE=tt||F010T" "so1-f16|||-|SO1" "so2-f16|||-|SO2")
for c in "${CONFIGS[@]}"; do
  IFS='|' read -r name vars extra fprg prg <<< "$c"
  [ -n "$ONLY" ] && [ "$ONLY" != "$name" ] && continue
  echo "== $name"
  rm -rf "$T/$name"; mkdir -p "$T/$name"
  env $vars HATARI_EXTRA="$extra" HD="$HDN" scripts/series.sh ${prg:-WC2}.PRG $V0 $N $STEP "$T/$name/a" > /dev/null || echo "   FAILED : $name ${prg:-WC2}.PRG"
  [ "$fprg" = - ] || env $vars HATARI_EXTRA="$extra" HD="$HDN" scripts/series.sh $fprg.PRG 400 4 300 "$T/$name/b" > /dev/null || echo "   FAILED : $name $fprg.PRG"
  tools/venv/bin/python -I - "$T/$name" "$OUT/$name.png" "$name" <<'PY'
import sys, glob, os
from PIL import Image, ImageDraw
src, out, name = sys.argv[1:4]
files = sorted(glob.glob(os.path.join(src, "a", "v*.png"))) + sorted(glob.glob(os.path.join(src, "b", "v*.png")))
if not files: sys.exit(0)
W, H, C = 320, 200, 4
rows = (len(files) + C - 1) // C
sheet = Image.new("RGB", (C * W, rows * (H + 12) + 14), (40, 40, 40))
d = ImageDraw.Draw(sheet); d.text((4, 1), name, fill=(255, 255, 0))
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB").resize((W, H))
    x, y = (i % C) * W, 14 + (i // C) * (H + 12)
    sheet.paste(im, (x, y))
    d.text((x + 4, y + H), ("flight " if "/b/" in f else "") + os.path.basename(f)[1:5] + " VBL", fill=(200, 200, 200))
sheet.save(out)
PY
done
rm -f "$HDN/F010.PRG" "$HDN/F010T.PRG"
echo "contact sheets in $OUT"
