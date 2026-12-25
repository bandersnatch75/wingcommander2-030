#!/bin/bash
# Special Operations 1's transfer of a Wing Commander II pilot (campaign.i's cm_transfer with CM_CAMPAIGN=1, SO1.EXE 0x36cce) against
# the original : a made-up SAVEGAME.WC2 (tools-py/wc/so1_transfer.py save), SO1.EXE in the bench with it (in the background) and CAMP
# through tools-py/wc/scripts/so1_transfer.txt (drive build/campaign/so1tr_c1) : the list, the line lit, the room, the pilot kept ; then
# without SAVEGAME.WC2 : the message (~1.5 min).
# CAMPAIGN=2 : Special Operations 2's (SO2.EXE : the made-up save as SAVEGAME.SO1, its first choice ; SAVE_AS=SAVEGAME.WC2 : the other).
cd "$(dirname "$0")/.." || exit 1
export CAMPAIGN=${CAMPAIGN:-1}
[ "$CAMPAIGN" = 2 ] && export SAVE_AS=${SAVE_AS:-SAVEGAME.SO1}
T=build/so${CAMPAIGN}_transfer${SAVE_AS:+_${SAVE_AS##*.}}
mkdir -p "$T" || exit 1
tools/venv/bin/python tools-py/wc/so1_transfer.py save "$T/SAVEGAME.WC2" || exit 1
tools/venv/bin/python tools-py/wc/so1_transfer.py orig "$T/SAVEGAME.WC2" "$T" > "$T/orig.log" 2>&1 &
ORIG=$!
mkdir -p "$T/none"
tools/venv/bin/python tools-py/wc/so1_transfer.py orig none "$T/none" > "$T/none/orig.log" 2>&1 &
NONE=$!
SAVE_WC2="$T/SAVEGAME.WC2" SAVE_NAME="${SAVE_AS:-SAVEGAME.WC2}" scripts/campaign.sh -t tools-py/wc/scripts/so1_transfer.txt so1tr "${VBLS:-6000}"
wait $ORIG || { echo "the original failed : $T/orig.log"; exit 1; }
scripts/campaign.sh -t tools-py/wc/scripts/so1_transfer.txt so1none 5000 > /dev/null      # (no SAVEGAME.WC2 : the message)
wait $NONE || { echo "the original failed : $T/none/orig.log"; exit 1; }
tools/venv/bin/python tools-py/wc/so1_transfer.py check "$T/none" build/campaign/so1none_c$CAMPAIGN; A=$?
tools/venv/bin/python tools-py/wc/so1_transfer.py check "$T" build/campaign/so1tr_c$CAMPAIGN && exit $A
