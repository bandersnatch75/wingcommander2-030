#!/usr/bin/env python3
# The sound for the 68030 (src/sound.i), taken from the player's copy (never distributed) :
# build/data/music.bin.
#   +0 : number of pieces (long : 41), then their offsets from the start of the file (longs) ;
#   then the offset of the start's messages (long), the offset of the AdLib's data, of the start of the player's state, of the Roland's
#   pieces (longs) ;
#   the pieces : the blocks of MUSIC.A00, decompressed (Origin's MIDI files), each at an even offset ;
#   the start's messages (music.start_messages : the Roland driver of STRAX.DRV block 0, the timbres of
#   WING2.TIM block 0) : number (word), then per message : length (word), bytes (even) ;
#   the AdLib's data (src/adlib.i) : the driver's first ADLIB_STATE bytes (STRAX.DRV block 1 : its variables and
#   tables, and the bytes it reads beyond them : adlib.py), then the timbres (WING2.TIM block 1 : a count, the
#   records of 48 bytes) ;
#   the bytes A70C-A800 of WC2.EXE's data segment, before anything is played (music.i : channels, their list, the drums) ;
#   the Roland's pieces (the MT-32 : MUSIC.R00, as many as MUSIC.A00's, in the same order) : their offsets from the start of the file
#   (longs), then the pieces.
# Usage : make_music.py [OUTPUT]
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from container import block  # noqa: E402
import music  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DGROUP = 0x1A00 + 0x19760            # place of the data segment in WC2.EXE
ADLIB_STATE = 0x2E8                 # (0xe7 + 2 x 0xff + 2 : a voice without a channel reads its bend there)


def blocks(name):
    out = []
    while True:
        try:
            out.append(block(name, len(out)))
        except IndexError:
            return out


def build():
    pieces = blocks("MUSIC.A00")
    roland = blocks("MUSIC.R00")
    assert len(roland) == len(pieces)
    head = 4 + 4 * len(pieces) + 16
    out = bytearray(head)
    struct.pack_into(">I", out, 0, len(pieces))
    for k, p in enumerate(pieces):
        struct.pack_into(">I", out, 4 + 4 * k, len(out))
        out += p
        if len(out) & 1:
            out.append(0)
    struct.pack_into(">I", out, 4 + 4 * len(pieces), len(out))
    msgs = music.start_messages(block("STRAX.DRV", 0), block("WING2.TIM", 0))
    out += struct.pack(">H", len(msgs))
    for m, _ in msgs:
        out += struct.pack(">H", len(m)) + bytes(m)
        if len(m) & 1:
            out.append(0)
    struct.pack_into(">I", out, 8 + 4 * len(pieces), len(out))
    out += block("STRAX.DRV", 1)[:ADLIB_STATE]
    out += block("WING2.TIM", 1)
    if len(out) & 1:
        out.append(0)
    struct.pack_into(">I", out, 12 + 4 * len(pieces), len(out))
    out += (ROOT / "orig/gog/WC2.EXE").read_bytes()[DGROUP + 0xA70C:DGROUP + 0xA801] + b"\0"
    struct.pack_into(">I", out, 16 + 4 * len(pieces), len(out))
    table = len(out)
    out += bytes(4 * len(roland))
    for k, p in enumerate(roland):
        struct.pack_into(">I", out, table + 4 * k, len(out))
        out += p
        if len(out) & 1:
            out.append(0)
    return bytes(out), len(pieces), len(msgs)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/data/music.bin"
    data, n, k = build()
    path.write_bytes(data)
    print(f"{path.name} : {n} pieces, {k} start messages, {len(data)} bytes")


if __name__ == "__main__":
    main()
