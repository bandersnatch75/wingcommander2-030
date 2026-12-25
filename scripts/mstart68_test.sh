#!/bin/bash
# The mission's start on the 68030 (src/mstart.i) against the model (tools-py/wc/mstart.py), stage by stage : FLIGHT assembled with
# -DMSTART_TEST -DMS_STAGE=n runs the start of each mission (C:\MSTART.IN : tools-py/wc/mstart68.py case) and writes the states,
# compared byte for byte with the model stopped at the same stage. Data : SOURCE=x tools-py/make_missions.py (FLIGHT.DAT's BASE, START).
# Usage : scripts/mstart68_test.sh [STAGE [SSM...]] (default : 100 = the whole start and make_fly.state_of, FLIGHT's state ; 99 without it ; the 48 missions) ; SHOW=n : gaps shown ; VBL.
# BENCH_EXE=SO1.EXE / SO2.EXE : Special Operations 1's / 2's missions (mstart.py capture with it first ; stage 99 : its references are not made).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
ST=${1:-100}; shift
tools/venv/bin/python tools-py/wc/mstart68.py case "$ST" "$@" || exit 1
rm -f build/campaign/hd/MSTART.OUT
C=""; [ "$BENCH_EXE" = SO1.EXE ] && C="-DFL_CAMPAIGN=1"   # (BENCH_EXE=SO1.EXE : SO1's 20 missions, FLIGHT.DAT's BASE1 and START1 ;
[ "$BENCH_EXE" = SO2.EXE ] && C="-DFL_CAMPAIGN=2"         #  SO2.EXE : SO2's, BASE2 and START2)
OPTS="-DMSTART_TEST=1 -DMS_STAGE=$ST $C" scripts/flight_one.sh 010 "${VBL:-1500}" > build/campaign/mstart68.log 2>&1
tools/venv/bin/python tools-py/wc/mstart68.py compare
