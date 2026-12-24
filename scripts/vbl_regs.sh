#!/bin/bash
# The Videl's registers at each VBL of a window (palette-safety rules: check the blackouts by the
# registers, not by screenshots). Runs PROG without a window and prints one line per VBL:
#   VBL  address ($ff8201/03/0d)  SPSHIFT ($ff8266)  non-black colours of $ff9800 (of 256),
#   a hash of both palettes ($ff8240 ST, $ff9800 Videl: the desktop's before the launch = after the exit)
# A non-black palette with an address the picture was not yet drawn in is a flash (judge it with
# captures: SHOTS="n m ..." VBLs into shots/regs_n.png).
# Usage: scripts/vbl_regs.sh PROG.PRG FROM TO   (MONITOR=vga, CPUCLOCK=32 HATARI_EXTRA=... apply)
# For the exit: a variant built with -DQUIT_AT=n (Esc at tick n).
source "$(dirname "$0")/hatari-common.sh"
PRG="${1:?PROG.PRG}"; FROM="${2:?FROM}"; TO="${3:?TO}"
make -C "$ROOT" -s || exit 1
T="$(mktemp -d)"
printf 'm $ff8200-$ff8210\nm $ff8240-$ff8260\nm $ff8266-$ff8268\nm $ff9800-$ff9c00\n' > "$T/d.ini"
: > "$T/i.ini"
for ((v = FROM; v <= TO; v++)); do
  printf 'b VBL = %d :trace :once :file %s\n' "$v" "$T/d.ini" >> "$T/i.ini"
done
for v in ${SHOTS}; do
  printf 'screenshot %s\n' "$ROOT/shots/regs_$v.png" > "$T/s$v.ini"
  printf 'b VBL = %d :trace :once :file %s\n' "$v" "$T/s$v.ini" >> "$T/i.ini"
done
mkdir -p "$ROOT/shots"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off \
  --fast-forward on --parse "$T/i.ini" --run-vbls $((TO + 5)) --auto "C:\\$PRG" > "$T/log" 2>&1
"$ROOT/tools/venv/bin/python" - "$T/log" "$FROM" <<'EOF'
import re, sys, hashlib
lines = open(sys.argv[1], errors="replace").read().splitlines()
v = int(sys.argv[2]) - 1
mem = {}
def flush():
    if not mem: return
    a = (mem.get(0xff8201, 0) << 16) | (mem.get(0xff8203, 0) << 8) | mem.get(0xff820d, 0)
    sp = (mem.get(0xff8266, 0) << 8) | mem.get(0xff8267, 0)
    nb = sum(1 for i in range(256) if any(mem.get(0xff9800 + 4 * i + k, 0) for k in range(4)))
    h = hashlib.md5(bytes(mem.get(x, 0) for x in list(range(0xff8240, 0xff8260)) + list(range(0xff9800, 0xff9c00)))).hexdigest()[:8]
    print(f"{v:5d}  ${a:06x}  ${sp:04x}  {nb:3d}  {h}")
for l in lines:
    m = re.match(r'^([0-9a-fA-F]{6,8}):\s+((?:[0-9a-fA-F]{2}\s+)+)', l)
    if m:
        addr = int(m.group(1), 16) & 0xffffff
        if addr == 0xff8200:
            flush(); mem = {}; v += 1
        for i, b in enumerate(m.group(2).split()):
            mem[addr + i] = int(b, 16)
flush()
EOF
rm -rf "$T"
