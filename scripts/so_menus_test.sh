#!/bin/bash
# Special Operations' introduction and menus in CAMP (CM_CAMPAIGN=n) against the original's pictures (tools-py/wc/so_menus.py : SOn.EXE in
# the bench) : tools-py/wc/scripts/menus.txt's shots 2 to 9 (~2 min). Usage : CAMPAIGN=2 scripts/so_menus_test.sh (default 2).
cd "$(dirname "$0")/.." || exit 1
export CAMPAIGN=${CAMPAIGN:-2}
O=build/so${CAMPAIGN}_menus
tools/venv/bin/python tools-py/wc/so_menus.py orig "$O" > "$O.log" 2>&1 &
P=$!
scripts/campaign.sh -t tools-py/wc/scripts/menus.txt menus > /dev/null 2>&1
wait $P || { echo "the original failed : $O.log"; exit 1; }
bad=0
for n in 2 3 4 5 6 7 8 9; do
  r=$(tools/venv/bin/python tools-py/wc/check_menus.py compare "build/campaign/menus_c$CAMPAIGN" "$n=$O/o$n.png"); echo "$r"
  [ "$(echo "$r" | awk '{print $3}')" = 0 ] || bad=1
done
exit $bad
