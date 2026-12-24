#!/bin/bash
# The transfer of a pilot of Wing Commander I (campaign.i's cm_transfer, 0x36dad) against the original : a made-up WC1 save
# (tools-py/wc/transfer.py wld), the original played through it in the bench (in the background) and CAMP.PRG through
# tools-py/wc/scripts/transfer.txt (OPTS=-DNO_INTRO=1, drive build/campaign/transfer) ; then their 8 pictures and the pilot kept (~1 min).
cd "$(dirname "$0")/.." || exit 1
T=build/transfer; D=build/campaign/transfer
mkdir -p "$T" "$D/WC1" || exit 1
tools/venv/bin/python tools-py/wc/transfer.py wld "$T/SAVEGAME.WLD" || exit 1
cp "$T/SAVEGAME.WLD" "$D/WC1/SAVEGAME.WLD"
tools/venv/bin/python tools-py/wc/transfer.py orig "$T/SAVEGAME.WLD" "$T" > "$T/orig.log" 2>&1 &
ORIG=$!
OPTS="-DNO_INTRO=1 $OPTS" scripts/campaign.sh -t tools-py/wc/scripts/transfer.txt transfer "${VBLS:-4000}"
wait $ORIG || { echo "the original failed : $T/orig.log"; exit 1; }
tools/venv/bin/python tools-py/wc/transfer.py check "$T" "$D"
