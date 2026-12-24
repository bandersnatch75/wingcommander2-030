#!/bin/bash
# Frame rate of a program: counts the screen flips (writes changing $ff8203) over 250 VBLs
# from a given VBL, without a window, and the real time they took (system 200 Hz counter
# $4ba: under Hatari + EmuTOS the Falcon's VBL may run at 60 Hz despite the PAL bit).
# Usage: scripts/fps.sh PROG.PRG [START_VBL]   (EmuTOS boots in >200 VBLs: start at 400+)
source "$(dirname "$0")/hatari-common.sh"
PRG="$1"; V0="${2:-600}"; N=250
make -C "$ROOT" -s || exit 1
TMP="$(mktemp -d)"
printf 'm $4ba 4\nb ($ff8203).b ! ($ff8203).b :trace\n' > "$TMP/arm.ini"
printf 'm $4ba 4\n' > "$TMP/end.ini"
printf "b VBL = $V0 :trace :once :file $TMP/arm.ini\nb VBL = $((V0 + N)) :trace :once :file $TMP/end.ini\n" \
  > "$TMP/init.ini"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --parse "$TMP/init.ini" \
  --run-vbls $((V0 + N + 2)) --auto "C:\\$PRG" > "$TMP/log.txt" 2>&1
n=$(grep -c "CPU breakpoint condition(s) matched" "$TMP/log.txt")
n=$((n - 2))                                     # (the two VBL breakpoints)
t=($(grep "^000004BA:" "$TMP/log.txt" | awk '{print strtonum("0x" $2 $3 $4 $5)}' 2>/dev/null))
if [ ${#t[@]} -lt 2 ]; then                      # (BSD awk: no strtonum)
  t=($(grep "^000004BA:" "$TMP/log.txt" | while read -r a b c d e _; do echo $((16#$b$c$d$e)); done))
fi
ticks=$((t[1] - t[0]))
awk -v n="$n" -v v="$N" -v t="$ticks" -v p="$PRG" 'BEGIN {
  s = t / 200; printf "%s: %d flips in %d VBLs, %.2f s (VBL at %.0f Hz): %.1f fps\n",
  p, n, v, s, v / s, n / s }'
rm -rf "$TMP"
