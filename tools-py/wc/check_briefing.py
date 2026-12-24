#!/usr/bin/env python3
# Checks the subtitle of the briefing (briefing.subtitle) against the original : the bench plays the
# path of the campaign (scripts/campaign.txt) up to the briefing ; at each new subtitle on
# the screen (lines 160-199), the model draws the next line on a copy of the memory of
# the original (same codes $C, $T, $D... ; font 0 found in its memory) ; area of the subtitle
# identical expected (the scenes are not modelled : only the colour of the text is compared).
# Usage : check_briefing.py [-d] [SERIES NUMBER]   (default : 1 0, Enyo 1) ; -d : the debriefing of the
# commander (0x35cf8) : flight of the campaign, player placed in front of the carrier (check_ia -l),
# landing, debriefing in the hangar, then the lines of the debriefing in the order given by their
# conditions (briefing.rest, computed on the original's memory at the first subtitle).
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import briefing  # noqa: E402
import pc  # noqa: E402
import check_ia  # noqa: E402


def main():
    a = sys.argv[1:]
    debrief = a[:1] == ["-d"]
    a = a[1:] if debrief else a
    series, number = (int(x) for x in a[:2]) if len(a) > 1 else (1, 0)
    reps = briefing.replies(series, number, briefing.DEBRIEFING if debrief else briefing.BRIEFING)
    import mission
    font = mission.block("FONTS.FNT", 0)[:64]
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
    b = bench.Bench()
    b.play("\n".join(lines if debrief else lines[:k + 1]))
    ds = b.base + bench.DGROUP
    rest = None
    if debrief:                          # (landing, then the debriefing of the hangar : 2 000 ticks)
        for _ in range(60):
            b.tick()
        check_ia.place_landing(b, ds * 16)
        t1 = b.ticks
        while b.ticks < t1 + 1900:
            b.tick()
    t0, der, i, ok, seen = b.ticks, None, 0, 0, []
    while b.ticks < t0 + 7000 and (rest is None or i < len(rest)) and i < len(reps) and reps[i][0] != briefing.END:
        b.tick()
        if b.ticks % 5:
            continue
        z = bytes(b.mu.mem_read(0xA0000 + 320 * 160, 320 * 40))
        h = hashlib.md5(z).hexdigest()
        if h == der or not any(z):
            der = h
            continue
        der = h
        ram = bytes(b.mu.mem_read(0, 0x100000))
        a = ram.find(font)                 # (font 0 loaded by the briefing, outside 9EB4)
        assert a > 0, "font 0 missing from the memory"
        p_font = ((a >> 4) << 16) | (a & 15)
        o = np.frombuffer(z, np.uint8).reshape(40, 320)
        if debrief and rest is None:        # (order of the lines : conditions on this memory)
            m = pc.MemPC(bytearray(ram), ds)
            m.t = check_ia.test_flight.TABLES
            rest = briefing.rest(m, reps)
            print("  rest :", rest)
        best = None
        cands = (i, i + 1) if rest is None else [rest[x] for x in (i, i + 1) if x < len(rest)]
        for j in cands:                      # (the next line, or one skipped without text)
            if j >= len(reps) or reps[j][0] == briefing.END:
                continue
            m = pc.MemPC(bytearray(ram), ds)
            m.t = check_ia.test_flight.TABLES
            m.sl(0x9EB4, p_font)
            briefing.subtitle(m, reps[j])
            e = np.frombuffer(bytes(m.ram[0xA0000 + 320 * 160:0xA0000 + 320 * 200]), np.uint8).reshape(40, 320)
            col = m.w(briefing.COLOURS + 2 * reps[j][1])
            d = int(((e == col) != (o == col)).sum())
            if best is None or d < best[0]:
                best = (d, j)
        d, j = best
        seen.append((b.ticks - t0, j, d))
        if d == 0:
            ok += 1
            i = (j if rest is None else rest.index(j)) + 1
        print(f"  tick {b.ticks - t0:5d} : reply {j:2d} ({reps[j][4][:40]!r}) : {d} pixels d'gap")
    n = len(rest) if rest is not None else sum(1 for r in reps if r[0] != briefing.END)
    print(f"{ok} subtitles out of {n} identical to the original")
    return 0 if ok == n else 1


if __name__ == "__main__":
    sys.exit(main())
