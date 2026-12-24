#!/usr/bin/env python3
# Render Wing Commander SFX from the PC AdLib driver to 8-bit PCM, pack into sfx.bin.
#
# The AdLib driver model (adlib.py) and the OPL2 chip model (opl2.py) render the 23 SFX
# records found in WC.EXE DGROUP to PCM.  Each sample is downsampled to 11025 Hz and
# converted to 8-bit signed (the same format the DSP expects for streaming).
#
# Outputs
# -------
# build/data/sfx.bin  : header (N, per-sample offset+length) then raw 8-bit signed PCM
# build/data/sfx_tab.i : assembly include with the DGROUP-offset-to-index mapping
#
# sfx.bin layout
# --------------
#   +0          : N_SFX              (big-endian long)
#   +4          : N_SFX entries of 8 bytes :
#                   data_offset      (long, from sfx.bin start)
#                   length           (long, bytes of PCM)
#   +4+N*8      : raw 8-bit signed PCM (all samples, concatenated, even-aligned)
#
# Usage : make_sfx.py [OUTPUT_DIR]

import struct
import sys
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools-py" / "wc"))
import adlib as A
import mission
import opl2

PA_AMIGA_CLK = 3546895
SFX_RATE = 11025
SFX_PERIOD = (PA_AMIGA_CLK + SFX_RATE // 2) // SFX_RATE  # 322

# Full SFX table from WC.EXE DGROUP : every 8-byte record from $516 to $63e.
# The game computes offsets as $516 + d4*8 so ALL slots must be present.
# Names for the 23 known SFX ; the rest get a generic name.
_KNOWN = {
    0x52e: "engine_loop", 0x536: "explosion_big", 0x54e: "hit_shield",
    0x56e: "engine_approach", 0x576: "afterburner", 0x586: "takeoff_rumble",
    0x58e: "mechanic", 0x596: "catapult", 0x59e: "fighter_flyby",
    0x5a6: "landing_touchdown", 0x5ae: "landing_taxi", 0x5b6: "launch_tube",
    0x5be: "laser_hit", 0x5c6: "laser_fire", 0x5de: "comm_beep",
    0x5ee: "missile_lock", 0x5fe: "funeral_music_1", 0x606: "funeral_music_2",
    0x60e: "warning_system", 0x616: "shield_alarm", 0x61e: "ejection_start",
    0x626: "ejection_chute", 0x62e: "barracks_door",
}
SFX_BASE = 0x516
SFX_LAST = 0x63e
SFX_RECORDS = []
for _off in range(SFX_BASE, SFX_LAST + 1, 8):
    _name = _KNOWN.get(_off, f"sfx_{_off:04x}")
    SFX_RECORDS.append((_off, _name))

# --- Read from WC.EXE ---
exe = (ROOT / "orig" / "gog" / "WC.EXE").read_bytes()
header_size = struct.unpack("<H", exe[8:10])[0] * 16
DGROUP_OFF = header_size + 0x1231 * 16


def read_record(off):
    d = exe[DGROUP_OFF + off:DGROUP_OFF + off + 8]
    return {
        "flags": d[0], "prog": d[1], "note": d[2], "vel": d[3],
        "time": d[4] | (d[5] << 8), "target": d[6],
    }


def read_chain(off):
    chain = []
    while True:
        rec = read_record(off)
        chain.append(rec)
        if not (rec["flags"] & 1):
            break
        off += 8
    return chain


# --- AdLib driver setup ---
drv_data = bytearray(mission.block("STRAX.DRV", 1))
tim_data = mission.block("WINGLDR.TIM", 1)
TIM_SEG = 0x1000
mem = bytearray(0x100000)
mem[TIM_SEG * 16:TIM_SEG * 16 + len(tim_data)] = tim_data


def fb(seg, off):
    return mem[((seg * 16 + off) & 0xFFFFF)]


def render_sfx(chain, max_ticks=300):
    m = A.Drv(bytearray(drv_data), fb)
    A.start(m, TIM_SEG, 0)
    m.out = []
    channel = 1
    all_writes = []
    tick_num = 0

    def flush(t):
        for reg, val in m.out:
            all_writes.append((t, reg, val))
        m.out = []

    flush(tick_num)
    rec_idx = 0
    rec = chain[rec_idx]
    A.program(m, channel, rec["prog"] - 1)
    flush(tick_num)
    A.note(m, channel, rec["note"], rec["vel"])
    flush(tick_num)
    current_note = rec["note"]
    ticks_left = rec["time"]

    for tick_num in range(1, max_ticks):
        A.tick(m)
        flush(tick_num)
        ticks_left -= 1
        if ticks_left > 0:
            continue
        flags = rec["flags"]
        if flags & 4:
            ticks_left = 1
            continue
        if flags & 2:
            target = rec["target"]
            if target > current_note:
                current_note += 1
            elif target < current_note:
                current_note -= 1
            if current_note != target:
                A.note(m, channel, current_note - (1 if current_note > target else -1), 0)
                flush(tick_num)
                A.note(m, channel, current_note, rec["vel"])
                flush(tick_num)
                ticks_left = rec["time"]
                continue
            else:
                current_note = rec["note"]
        if flags & 8:
            A.note(m, channel, current_note, 0)
            flush(tick_num)
            A.note(m, channel, rec["note"], rec["vel"])
            flush(tick_num)
            current_note = rec["note"]
            ticks_left = rec["time"]
            continue
        if flags & 1:
            rec_idx += 1
            if rec_idx < len(chain):
                rec = chain[rec_idx]
                A.note(m, channel, current_note, 0)
                flush(tick_num)
                if rec["prog"]:
                    A.program(m, channel, rec["prog"] - 1)
                    flush(tick_num)
                A.note(m, channel, rec["note"], rec["vel"])
                flush(tick_num)
                current_note = rec["note"]
                ticks_left = rec["time"]
                continue
        A.note(m, channel, current_note, 0)
        flush(tick_num)
        for t in range(tick_num + 1, tick_num + 30):
            A.tick(m)
            flush(t)
        break

    if not all_writes:
        return None
    samples = opl2.render(all_writes, rate=SFX_RATE)
    # Trim trailing silence
    threshold = 64
    end = len(samples)
    while end > 0 and abs(samples[end - 1]) < threshold:
        end -= 1
    end = min(len(samples), end + SFX_RATE // 10)
    return samples[:end]


def to_s8(samples):
    """Convert 32-bit signed PCM to 8-bit signed, normalized to use full range."""
    arr = np.array(samples, dtype=np.float64)
    peak = np.max(np.abs(arr))
    if peak < 1:
        return bytes(len(arr))
    arr = arr * (120.0 / peak)
    arr = np.clip(arr, -128, 127)
    return arr.astype(np.int8).tobytes()


def render_tap():
    """Render the conductor's tap (AdLib channel 18, note 0x30, velocity 0x60)."""
    m = A.Drv(bytearray(drv_data), fb)
    A.start(m, TIM_SEG, 0)
    m.out = []
    all_writes = []
    def flush(t):
        for reg, val in m.out:
            all_writes.append((t, reg, val))
        m.out = []
    flush(0)
    A.program(m, 18, 0)
    flush(0)
    A.note(m, 18, 0x30, 0x60)
    flush(0)
    for t in range(1, 30):
        A.tick(m)
        flush(t)
    A.note(m, 18, 0x30, 0)
    flush(30)
    for t in range(31, 50):
        A.tick(m)
        flush(t)
    if not all_writes:
        return None
    return opl2.render(all_writes, rate=SFX_RATE)


def build():
    pcm_blobs = []
    entries = []
    for off, name in SFX_RECORDS:
        chain = read_chain(off)
        rec = chain[0]
        max_t = 180 if rec["flags"] & (4 | 8) else 300
        samples = render_sfx(chain, max_ticks=max_t)
        if samples is None:
            pcm = b"\x00\x00"
        else:
            pcm = to_s8(samples)
            if len(pcm) < 2:
                pcm = b"\x00\x00"
        entries.append((off, name, len(pcm)))
        pcm_blobs.append(pcm)

    # Extra: conductor's tap (intro percussion)
    tap_samples = render_tap()
    if tap_samples is not None:
        pcm = to_s8(tap_samples)
        if len(pcm) < 2:
            pcm = b"\x00\x00"
    else:
        pcm = b"\x00\x00"
    entries.append((0xffff, "conductor_tap", len(pcm)))
    pcm_blobs.append(pcm)

    n = len(entries)
    hdr_size = 4 + n * 8
    if hdr_size & 1:
        hdr_size += 1

    out = bytearray(hdr_size)
    struct.pack_into(">I", out, 0, n)

    pcm_offset = hdr_size
    for i, (off, name, length) in enumerate(entries):
        struct.pack_into(">II", out, 4 + i * 8, pcm_offset, length)
        pcm_offset += length
        if pcm_offset & 1:
            pcm_offset += 1

    for blob in pcm_blobs:
        out += blob
        if len(out) & 1:
            out.append(0)

    return bytes(out), entries


def write_tab(entries, path):
    base = entries[0][0]
    n_table = len([e for e in entries if e[0] != 0xffff])
    tap_idx = next((i for i, e in enumerate(entries) if e[1] == "conductor_tap"), -1)
    lines = [
        "; sfx_tab.i - generated by make_sfx.py, do not edit",
        f"SFX_COUNT\tequ\t{len(entries)}",
        f"SFX_TABLE_COUNT\tequ\t{n_table}",
        f"SFX_PERIOD\tequ\t{SFX_PERIOD}",
        f"SFX_BASE\tequ\t${base:04x}",
    ]
    if tap_idx >= 0:
        lines.append(f"SFX_TAP\tequ\t{tap_idx}")
    lines += [
        "",
        "; Index = (DGROUP_offset - SFX_BASE) / 8, range-checked against SFX_TABLE_COUNT.",
        "; Entries (for reference) :",
    ]
    for i, (off, name, length) in enumerate(entries):
        lines.append(f";\t{i:2d}  ${off:04x}  {name}")
    lines.append("")
    path.write_text("\n".join(lines) + "\n")


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "data"
    outdir.mkdir(parents=True, exist_ok=True)

    data, entries = build()
    bin_path = outdir / "sfx.bin"
    bin_path.write_bytes(data)
    tab_path = outdir / "sfx_tab.i"
    write_tab(entries, tab_path)

    total_pcm = sum(e[2] for e in entries)
    print(f"sfx.bin : {len(entries)} SFX, {len(data)} bytes "
          f"({total_pcm} PCM, rate {SFX_RATE} Hz, period {SFX_PERIOD})")
    for i, (off, name, length) in enumerate(entries):
        dur = length * 1000 // SFX_RATE
        print(f"  {i:2d} ${off:03x} {name:25s} {length:6d} bytes  {dur:4d} ms")
    print(f"  {tab_path.name}")


if __name__ == "__main__":
    main()
