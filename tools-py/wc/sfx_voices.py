#!/usr/bin/env python3
# How many of the OPL2's channels the sound effects keep busy at once (the music with samples : the OPL2 would play only the
# effects, skipping its silent channels ; docs/decisions.md 2026-12-24). The bench plays the game with the AdLib (WC2.CFG
# "v a904") through a script (default : shots_ems.txt with BENCH_EMS=1, the game as the GOG copy : the player shoots, launches,
# burns, then the autopilot to the fight), then TICKS more ; the OPL's writes go into opl2.Light (src/opl.a56's envelopes, at
# 24 585 Hz, an update each 16 samples). After each tick, three ways to call a channel busy :
#   env   : the key on, or an operator's envelope not at the bottom (0x1FF)
#   gain  : an operator that reaches the output (the carrier ; the modulator too when conn = 1) has a gain > 0 (what the DSP could
#           skip without changing a bit)
#   48dB  : that gain above GAIN[256] (48 dB under the top : not heard under the music)
# "alone" : a second opl2.Light that gets only the effects' voices' writes (and the chip's own registers) : their tails ring on as
# with samples, where the music no longer takes their voices back (busy : gain, 48dB).
# Its owner : the AdLib driver's voice v = the OPL's channel v, its MIDI channel (block 86 + v, from 0), that channel's owner in
# the sequencer (A752 + channel + 1 : the sequencer counts from 1 ; 1 the music, 2 an effect ; the drums' channels, 10 and 11-26 :
# the music), taken while its key is on (the tail after keeps it).
#   sfx_voices.py [-s SCRIPT] [TICKS]   -> the counts, flight only (the first step on), and the busiest seconds
import argparse
import collections
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("BENCH_CFG", "v a904")
os.environ.setdefault("BENCH_EMS", "1")
import bench  # noqa: E402
import opl2  # noqa: E402

NOTE_PTR, ENTRY_NOTE = 0xAE54, 0x74D        # (check_adlib.py : the driver's entry 5, far)
CHAN, STAGE = 0x86, 0x6E                     # the driver's block : MIDI channel per voice (FF none), stage (> 1 : key on)
OWNER = 0xA752                               # DGROUP : the owner per channel (music.i MU_OWNER)
BOTTOM = 0x1FF << 12
UPDATES = opl2.RATE_DSP / 60 / 16            # envelope updates a tick
QUIET = opl2.GAIN[256]
WAYS = ("env", "gain", "48dB")
OP_CH = {o: c for c in range(9) for o in (c % 3 + 8 * (c // 3), c % 3 + 8 * (c // 3) + 3)}   # operator offset -> channel


def channel_of(r):
    """The OPL's register -> its channel (None : the chip's own)."""
    if 0xA0 <= r <= 0xC8 and (r & 0xF) <= 8:
        return r & 0xF
    if 0x20 <= r <= 0xF5 and (r & 0xE0) != 0xA0 and (r & 0xE0) != 0xC0:
        return OP_CH.get(r & 0x1F)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticks", type=int, nargs="?", default=3600)
    ap.add_argument("-s", "--script", default=str(Path(__file__).parent / "scripts" / "shots_ems.txt"))
    a = ap.parse_args()
    b = bench.Bench()
    ds = (b.base + bench.DGROUP) * 16
    chip = opl2.Light(opl2.RATE_DSP, 16)
    alone = opl2.Light(opl2.RATE_DSP, 16)
    alone_b0 = [0] * 9                       # (its last B0 write per channel)
    st = {"base": None, "k": 0, "acc": 0.0, "own": [0] * 9, "seen": collections.Counter()}
    rows = []                                # (tick, step, {(way, owner) : busy channels}, effects with the key on)

    def at_tick(b):
        if st["base"] is None:
            o, sg = struct.unpack("<HH", b.mu.mem_read(ds + NOTE_PTR, 4))
            if sg and o >= ENTRY_NOTE:
                st["base"] = sg * 16 + o - ENTRY_NOTE
        blk = b.mu.mem_read(st["base"], 0x100) if st["base"] is not None else None
        own = b.mu.mem_read(ds + OWNER, 32)
        if blk is not None:
            for v in range(9):                     # (the owners first : this tick's writes are the notes they set)
                c = blk[CHAN + v]
                if blk[STAGE + v] > 1 and c != 0xFF:
                    st["own"][v] = own[c + 1] if 1 <= c <= 8 else 1
        for _, r, v in b.opl[st["k"]:]:
            chip.write(r, v)
            c = channel_of(r)
            if c is None or st["own"][c] == 2:
                alone.write(r, v)
            elif 0xB0 <= r <= 0xB8 and not v & 0x20 and alone.ch[c].ops[0].key:   # (the key off of an effect's note whose voice
                alone.write(r, (alone_b0[c] & ~0x20) & 0xFF)                     # the music takes back in the same tick)
            if c is not None and 0xB0 <= r <= 0xB8 and (c is None or st["own"][c] == 2):
                alone_b0[c] = v
        st["k"] = len(b.opl)
        st["acc"] += UPDATES
        while st["acc"] >= 1:
            chip.eg_update()
            alone.eg_update()
            st["acc"] -= 1
        if blk is None:
            return
        n = collections.Counter()
        keys = 0
        for v in range(9):
            c = blk[CHAN + v]
            on = blk[STAGE + v] > 1
            o = st["own"][v]
            keys += on and o == 2
            ops = chip.ch[v].ops
            out = [chip.gains[v][1]] + ([chip.gains[v][0]] if chip.conns[v] & 1 else [])
            busy = {"env": any(op.key for op in ops) or any(chip.lev[v][k] != BOTTOM for k in range(2)),
                    "gain": max(out) > 0, "48dB": max(out) > QUIET}
            for w in WAYS:
                if busy[w]:
                    n[(w, o)] += 1
            if busy["gain"]:
                st["seen"][(c, o)] += 1
            out = [alone.gains[v][1]] + ([alone.gains[v][0]] if alone.conns[v] & 1 else [])
            if max(out) > 0:
                n[("alone", 2)] += 1
            if max(out) > QUIET:
                n[("alone48", 2)] += 1
        rows.append((b.ticks, b.step, n, keys))

    b.at_tick.append(at_tick)
    b.play(Path(a.script).read_text())
    for _ in range(a.ticks):
        if b.done is not None:
            break
        b.tick()
    fl = [r for r in rows if r[1]]
    print(f"{len(rows)} ticks, {len(fl)} in flight (ticks {fl[0][0] if fl else '-'}-{fl[-1][0] if fl else '-'})")
    print("channels with a gain, by (MIDI channel, owner) :", dict(sorted(st["seen"].items(), key=str)))

    def show(name, vals):
        h = collections.Counter(vals)
        tot = sum(h.values())
        cum, p99 = 0, 0
        for k in sorted(h):
            cum += h[k]
            if cum < 0.99 * tot:
                p99 = k + 1
        line = " ".join(f"{k}:{100 * h[k] / tot:.1f}%" for k in sorted(h))
        print(f"{name:22s} max {max(h)}  99% {p99}  mean {sum(k * c for k, c in h.items()) / tot:.2f}  {line}")
    show("effects, key on", [r[3] for r in fl])
    for w in WAYS:
        show(f"effects busy ({w})", [r[2][(w, 2)] for r in fl])
        show(f"music busy ({w})", [r[2][(w, 1)] for r in fl])
        show(f"no owner busy ({w})", [r[2][(w, 0)] for r in fl])
    show("effects alone (gain)", [r[2][("alone", 2)] for r in fl])
    show("effects alone (48dB)", [r[2][("alone48", 2)] for r in fl])
    sec = collections.defaultdict(list)                  # the busiest seconds (effects, gain)
    for r in fl:
        sec[r[0] // 60].append(r[2][("alone", 2)])
    top = sorted(sec.items(), key=lambda s: (-max(s[1]), -sum(s[1])))[:8]
    print("busiest seconds (tick // 60 : max, mean effects alone) :",
          ", ".join(f"{s}: {max(v)}, {sum(v) / len(v):.1f}" for s, v in sorted(top)))

if __name__ == "__main__":
    main()
