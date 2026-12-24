#!/usr/bin/env python3
# Checks the model of the radio and of the message line (radio.py) against the original run in the bench WITH expanded memory
# (BENCH_EMS=1, set here : faces, speech), in the first fight of the campaign : each function called on random states of the radio
# (who talks, what waits, the line, the face going out...), the WHOLE data segment compared after the call ; the far pointers by
# their meaning (the face's pilot, the line's text) ; the speech by the block of COMMUNIC.Snn read. 0 gap expected.
# Usage : test_radio.py [N [SEED [FUNCTION]]]
import copy
import os
import random
import sys
from pathlib import Path
os.environ["BENCH_EMS"] = "1"
sys.path.insert(0, str(Path(__file__).parent))
import flight as f
import radio as r
import start_state
import test_ai
import test_weapons as t
from container import blocks
from flight import TYPE, STATE, SIDE
from loop import VIEW
from test_flight import Report, gaps, SOUND, CLOCK

# far pointers (compared by meaning), what only the drawing reads, the speech's driver (its blocks : compared by the file read)
POINTERS = [(r.LINE, r.LINE + 4), (r.FACE, r.FACE + 4), (r.STATIC, r.STATIC + 4)]
DRAWN = [(0x898, 0x89C), (0x916, 0x91A), (0xB396, 0xB397), (0x46C1, 0x46C5)]
SPEECH = [(0x73A, 0x746), (0xB120, 0xB132), (0xC246, 0xC2A0), (0xB238, 0xB2A0), (0xC3B4, 0xC406)]
FILES = [(0xA913, 0xA923), (0xA520, 0xA524), (0xDD34, 0xDD38),      # the memory in EMS, the files (what was read last),
         (0xA4F0, 0xA50E), (0xF14E, 0xF152), (0x94, 0x96)]       # the far heap, the C library's errno (8 : DOS's memory full ;
                                                                 #  the game frees, reads again : the block read twice)
PILOT_FILES = sorted(int(p.name[-2:]) for p in r.GAMEDAT.glob("COMMUNIC.S[0-9][0-9]"))


def fight():
    """The bench in the fight of the first navigation point, after a first talk (the faces loaded)."""
    o = t.start()
    try:
        test_ai.to_the_point(o, random.Random(1))
    except AssertionError:                                  # (the flames' tables : not with expanded memory)
        pass
    b = o.b
    for _ in range(3000):
        b.tick()
        d = b.dgroup()
        m = f.Mem(d, t.TABLES)
        if b.speech and m.w(r.PLAYING) == 0 and m.w(r.TALKER) == -1 and r.face_loaded(m):
            break
    assert r.face_loaded(f.Mem(b.dgroup(), t.TABLES)), "no talk in the fight"
    return o


DS = 0


def state(m, rnd, d0):
    """Random state of the radio."""
    r.MODEL_FACE = None
    c = rnd.choice
    ships = [i for i in range(1, 10) if m.w(TYPE + 2 * i) >= 12]
    for i in range(1, 10):
        m.sb(r.QUEUE + i, c([-1, -1, -1, rnd.randint(0, 0x1A)]))
        if i in ships:
            m.sb(r.PILOTS + i, c([-1] + PILOT_FILES))
            m.sw(0x6FE0 + 2 * i, c([0, 4, 8, 3]))
            m.sw(0x6E6E + 2 * i, c([0, 5]))
            m.sw(0xC406 + 2 * i, rnd.randint(0, 8))
            m.sw(STATE + 2 * i, c([0, 0, 0, 9]))
            m.sw(r.KNOWN + 2 * i, c([0, 1, 1]))
    talker = c([-1, -1] + ships)
    m.sw(r.TALKER, talker)
    m.sw(r.TALKER2, m.b(r.PILOTS + talker) if talker != -1 else -1)
    m.sw(r.PILOT, m.w(r.TALKER2))
    m.sw(r.SPOKEN, c([0, 1]))
    m.sw(r.ENDING, c([0, 0, 1, 2, 3, 4]))
    m.sw(r.PLAYING, c([0, 0, 1]))
    m.sw(0xAE, c([0] * 8 + [1]))
    m.sw(VIEW, c([0] * 8 + [1]))
    m.sb(r.NO_FACE, c([0] * 8 + [1]))
    m.sw(r.PULSE, rnd.randint(0, 1000))
    m.sw(r.ERRNO, c([0, 2]))
    if c([0, 1, 1]):                                       # the face loaded (Shadow's) or not
        m.sw(r.FACE_OF, c([11, 11, c(PILOT_FILES)]))
    else:
        m.sl(r.FACE, 0)
        m.sw(r.FACE_OF, c([-1, 11]))
    if c([0, 1]):                                          # the centre screen : the face's mode on its stack
        m.sb(r.SLOT_N + 1, 1)
        m.sw(r.SLOT + 8 + 2, r.FACE_MODE)
    else:
        m.sb(r.SLOT_N + 1, 0)
    line = c([0, 0, 1, 2, 30, -1])
    m.sw(r.LINE_TIME, line)
    if line > 0:
        m.sw(r.LINE, 0xA81)                                 # "OUT OF RANGE"
        m.sw(r.LINE + 2, DS)                                # (the data segment)
        m.line_text = r.cstr(m, 0xA81)
    else:
        m.sl(r.LINE, 0)
    if c([0] * 6 + [1]):
        k = rnd.randint(0, 9)
        m.sb(r.ASK_PILOT, m.b(0x7609 + 60 * k))
        m.sb(r.ASK_MSG, rnd.randint(0, 20))
    else:
        m.sb(r.ASK_PILOT, -1)
    for _ in range(50):                                     # 1 time in 3 : a taunt is tried (rnd(5000) > 4998)
        m.sl(f.RANDOM, rnd.getrandbits(32))
        q = f.Mem(m.d, m.t)
        if (q.random(5000) > 0x1386) == (rnd.random() < 0.3):
            break


def speech_read(reads):
    """(pilot, file position) of the speech blocks read : COMMUNIC.Snn at a block's offset."""
    out = []
    for path, pos, n in reads:
        name = Path(str(path)).name.upper()
        if name.startswith("COMMUNIC.S") and pos in offsets(name) and (not out or out[-1] != (int(name[-2:]), pos)):
            out.append((int(name[-2:]), pos))
    return out


def offsets(name):
    return [b[0] for b in blocks((r.GAMEDAT / name).read_bytes())]


def speech_model(m):
    return [(p, offsets(f"COMMUNIC.S{p:02d}")[n]) for p, n in m.speech]


FUNCTIONS = {
    "queue": (0xCC08, lambda m, rnd: [], lambda m, a: r.queue(m)),
    "say": (0x2ADD0, lambda m, rnd: [rnd.choice([0] + list(range(1, 10))), rnd.randint(0, 0x1A)], lambda m, a: r.say(m, *a)),
    "ask": (0xD278, lambda m, rnd: [rnd.randint(0, 0x1A), rnd.randint(1, 9)], lambda m, a: r.ask(m, *a)),
    "tick": (0x9A6A, lambda m, rnd: [], lambda m, a: r.tick(m)),
    "face": (0xD068, lambda m, rnd: [], lambda m, a: r.face(m)),
    "talk end": (0x2AC6A, lambda m, rnd: [], lambda m, a: r.talk_end(m)),
}


def functions(o, n, rnd, rep, only=None):
    global DS
    o.listen()
    b, mu = o.b, o.b.mu
    DS = o.ds >> 4
    d0 = b.dgroup()
    stub = t.RETURN + 16
    mu.mem_write(stub, b"\xB8\x01\x00\xCB")                 # mov ax, 1 ; retf : the drawing functions of the driver
    reads = []
    b.after_read.append(lambda b, path, pos, lin, size: reads.append((path, pos, size)))
    seed = rnd.random()
    for turn in range(n):
        for name, (off, args, model) in FUNCTIONS.items():
            if only and name != only:
                continue
            rnd = random.Random(f"{seed} {turn} {name}")
            m = f.Mem(d0, t.TABLES)
            for a in (0xDED6, 0xDF2A, 0xDEDA, 0xDEDE, 0xDEEA):
                m.sw(a, stub & 15)
                m.sw(a + 2, stub >> 4)
            state(m, rnd, d0)
            a = args(m, rnd)
            before = bytes(m.d)
            keep = copy.deepcopy((b.ems, b.speech, b.sb_due, b.log))
            frame = bytes(mu.mem_read(0xE0000, 0x10000))          # (the EMS frame : above what call gives back)
            reads.clear()
            try:
                got = o.call(off, a, before)[1]
            except AssertionError as e:
                got = str(e)
            b.ems, b.speech, b.sb_due, b.log = keep
            mu.mem_write(0xE0000, frame)
            try:
                model(m, a)
            except AssertionError as e:
                rep.note("(not modelled : " + str(e).split(" :")[0] + ")", True)
                continue
            if isinstance(got, str):
                rep.note(name + " (original)", False, (a, got))
                continue
            g = gaps(got, m.d, SOUND + CLOCK + POINTERS + DRAWN + SPEECH + FILES + o.stack(len(a)))
            o_m = f.Mem(got, t.TABLES)
            for p, (lo, hi) in ((r.FACE, POINTERS[1]), (r.STATIC, POINTERS[2])):
                if (o_m.l(p) != 0) != (m.l(p) != 0):
                    g.append(p)
            o_text = r.cstr(o_m, o_m.w(r.LINE)) if o_m.l(r.LINE) and o_m.w(r.LINE + 2) == o.ds >> 4 else None
            if o_m.l(r.LINE) and o_m.w(r.LINE + 2) != o.ds >> 4:
                o_text = "far"
            if o_text != (m.line_text if m.l(r.LINE) else None):
                g.append(r.LINE)
            said = speech_read(reads)
            rep.note(name, not g and said == speech_model(m),
                     (a, [(f"{x:04x}", before[x], "->", got[x], "model", m.d[x]) for x in g[:12]], "text", o_text, m.line_text,
                      "speech", said, m.speech))
            rep.sounds(name, o, m, a)


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 100), (2, 1))]
    rnd = random.Random(seed)
    o, rep = fight(), Report()
    functions(o, n, rnd, rep, *sys.argv[3:4])
    wrong = rep.show("radio and message line, random states")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
