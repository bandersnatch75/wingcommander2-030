#!/bin/bash
# The scenes' speech and effects through the Falcon's player, in Hatari (src/say_t.s, SAYT.PRG) : four lines read and said, two effects ; the
# lines, the times and the sound recorded checked by tools-py/wc/test_say68.py. ~1 min (real time : the sound). Its own drive (build/sayt,
# with the player's files : never distributed). Usage : scripts/say_test.sh [-DNO_EFFECTS=1]
# The TT (its DMA sound, no effects : no DSP) : SAY_VBL=2500 MACHINE=tt scripts/say_test.sh -DNO_EFFECTS=1
cd "$(dirname "$0")/.." || exit 1
D="$PWD/build/sayt"
rm -rf "$D"; mkdir -p "$D/hd/GAMEDAT" || exit 1
cp orig/gog/GAMEDAT/SPEECH.S00 orig/gog/GAMEDAT/SPEECH.S10 "$D/hd/GAMEDAT/" || exit 1
make -s build/data/music.bin build/data/opl_tab.bin build/data/opl.dsp build/data/opl68tab.i build/data/loader.boot || exit 1
tools/bin/vasmm68k_mot -m68030 -Ftos -quiet "$@" -I src -I build/data -o "$D/hd/SAYT.PRG" src/say_t.s || exit 1
HD="$D/hd" source scripts/hatari-common.sh
tools/venv/bin/python tools-py/wc/test_say68.py make "$D/hd" || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound 49170 --sound-sync on --fast-forward off \
  --avirecord on --avi-file "$D/s.avi" --run-vbls ${SAY_VBL:-1500} --auto 'C:\SAYT.PRG' > "$D/log.txt" 2>&1
tools/venv/bin/python tools-py/avi_sound.py "$D/s.avi" "$D/s.wav" || exit 1
rm -f "$D/s.avi"
tools/venv/bin/python tools-py/wc/test_say68.py compare "$D/hd" "$D/s.wav"
