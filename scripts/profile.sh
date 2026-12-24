#!/bin/bash
# Hatari's profiler on a program built with its symbols (scripts/variant.sh): CPU cycles per
# routine between two VBLs, in ms per frame at 16 MHz (frames: the calls of FRAME, the routine
# called once a frame, default show_screen). Profile before optimising (FRAMEWORK.md section 7).
# Usage: scripts/profile.sh NAME.PRG [FROM_VBL] [TO_VBL] [LINES]
#   SKIP="sfx_pos ...": routines also left out of a second total (Hatari's own costs: section 12)
source "$(dirname "$0")/hatari-common.sh"
PRG="$1"; V0="${2:-1000}"; V1="${3:-1500}"; N="${4:-20}"
[ -n "$PRG" ] || { sed -n '2,7p' "$0"; exit 1; }
T="$(mktemp -d)"
# (every breakpoint :trace: without it Hatari stops in its debugger and a run without a window
# waits for ever)
printf 'symbols prg\nprofile on\n' > "$T/a.ini"
printf 'profile addresses 0\n' > "$T/b.ini"
printf "b VBL = $V0 :trace :once :file $T/a.ini\nb VBL = $V1 :trace :once :file $T/b.ini\n" > "$T/i.ini"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off \
  --fast-forward on --parse "$T/i.ini" --run-vbls $((V1 + 5)) --auto "C:\\$PRG" > "$T/log" 2>&1
"$ROOT/tools/venv/bin/python" - "$T/log" "$N" "${FRAME:-show_screen}" "${SKIP:-}" <<'PY'
import re, sys, collections
log, lines, frame_sym, skip = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4].split()
cur, tot, calls, all_ = None, collections.Counter(), {}, 0
for l in open(log):
    m = re.match(r'^([A-Za-z_][\w.]*):\s*$', l)          # a symbol: the lines after are its own
    if m: cur = m.group(1); continue
    m = re.search(r'\((\d+), (\d+), (\d+), (\d+)\)\s*$', l)   # (instructions, cycles, ...)
    if m and re.match(r'^[0-9a-f]{8} ', l):
        tot[cur] += int(m.group(2)); all_ += int(m.group(2))
        calls.setdefault(cur, int(m.group(1)))           # (its first instruction: the calls)
frames = calls.get(frame_sym, 0)
if not frames:
    sys.exit(f"no frame counted ({frame_sym} not run, or no symbols: build with scripts/variant.sh)")
ms = lambda v: v / frames / 16e3
rest = all_ - sum(tot[k] for k in skip)
print(f"{frames} frames; per frame: {ms(all_):.1f} ms at 16 MHz" + (f", without {' '.join(skip)} {ms(rest):.1f} ms" if skip else ""))
for k, v in tot.most_common(lines):
    print(f"  {k or '?':24s} {ms(v):6.2f} ms  ({calls.get(k, 0) / frames:.1f} calls)")
PY
rm -rf "$T"
