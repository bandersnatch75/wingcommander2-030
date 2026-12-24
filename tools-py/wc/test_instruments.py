#!/usr/bin/env python3
# Model of the instruments (instruments.py) against WC2.EXE : test_instruments.py [STEPS [SEED [DAMAGE]]]. The first flight run in the
# bench with random keys (stick, speed, N, T, L) ; each step, front view : the words changed by 0xd584, and the pixels of the
# cockpit, of the sight and of the box around the target. DAMAGE 1 : shields, armour, fuel, energy of the ships changed at random ;
# 2 : a wingman becomes an enemy too. STATE=lock : the first fight of the fifth series instead (start_state.STATES) : weapons
# screen, lock of the missiles, lead sight ; an enemy brought in front of the player now and then ; keys W, G, Return too.
import os
import random
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import bench
import flight
import instruments as ins
import lock
import radio
import vidcom
import scale
import start_state
import test_lock
from container import blocks
from images import collection, image
from test_flight import Original, TABLES
from unicorn import UC_HOOK_CODE

ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "orig/gog/GAMEDAT"
COMPARED = ([(ins.TARGET, 1), (ins.LOCKED, 2), (0x46CF, 2), (ins.INK, 1), (ins.SEEN_N, 1), (ins.DOT_TARGET, 2), (ins.RANGE, 4)]
            + [(ins.SEEN + k, 1) for k in range(9)] + [(ins.SEEN_D + 2 * k, 2) for k in range(9)]
            + [(a + 2 * k, 2) for a in (ins.DOT_X, ins.DOT_Y) for k in range(11)] + [(ins.LIGHTS + k, 1) for k in (0, 1, 2, 3, 4, 6)]
            + [(ins.GOING, 3), (ins.GOING_Y, 2), (lock.DONE, 2), (lock.ENDED, 2)]
            + [(radio.FIELD + 15 * s + k, 1) for s in (0, 1) for k in range(15) if not 0xD <= k < 0xF] + [(radio.FIELD_TEXT, 41)]
            + [(vidcom.STATE, 1), (vidcom.RECIPIENT, 1), (vidcom.COUNT, 2), (vidcom.VALID, 2), (vidcom.TEXTS, 14), (vidcom.VALUES, 7),
               (vidcom.TITLE, 2), (vidcom.TITLE_BUF, 40), (vidcom.TAUNT, 2), (radio.SLOT_SHOWN + 2, 2), (radio.SLOT + 8, 8), (radio.SLOT_N + 1, 1)])
LOCK = [(a, 2) for a in (lock.LOCK, lock.ENDED, lock.TURN, lock.DONE, lock.AIMED, lock.SYMBOL_X, lock.LEAD, lock.ALIGNED, lock.LEAD_X,
                         lock.TARGET_LOCKED)] + [(lock.BLINK, 1)]
start_state.use(os.environ.get("STATE", "start"))


class Pictures:
    """Pictures and font of the instruments, from the player's copy."""
    def __init__(self):
        self.files = {}
        known = start_state.images()
        self.gauges, self.cross = self.block(*known["gauges"]), self.block(*known["cross"])
        self.classes = {int(k[6:]): self.block(*v) for k, v in known.items() if k.startswith("class ")}
        self.font = self.block("FONTS.FNT", 2)
        self.view_font = self.block("FONTS.FNT", 1)              # (the message line)
        self.outline = self.block(*known["outline"]) if "outline" in known else None
        self.arcs = self.block(*known["arcs"]) if "arcs" in known else None
        self.ship, self.windows = start_state.cockpit()
        self.cockpit = image(self.block(self.ship, 0), collection(self.block(self.ship, 0))[0])[0]

    def block(self, name, k):
        if name not in self.files:
            self.files[name] = blocks((G / name).read_bytes())
        return bytes(self.files[name][k][3])


def hurt(d, rnd, enemy=False):
    """The state with the shields, armour, fuel, energy of a ship at random."""
    m = flight.Mem(bytearray(d))
    t = rnd.choice([0, 0, 0] + [i for i in range(1, 10) if m.w(ins.TYPE + 2 * i) >= 12])
    r = ins.CLASSES + ins.RECORD * m.b(ins.CLASS + t)
    low = rnd.choice([1, 4, 20])
    for a, full in ([(ins.SHIELD + 4 * t + 2 * k, r + 0xDF + 2 * k) for k in (0, 1)]
                    + [(ins.ARMOUR + 8 * t + 2 * k, r + 0xE3 + 2 * k) for k in range(4)]):
        m.sw(a, max(1, rnd.randint(0, m.w(full)) // low))
    if t == 0:
        m.sl(ins.FUEL, rnd.randint(1000, m.l(ins.CLASSES + 0x22)) // low)
        m.sw(ins.ENERGY, rnd.randint(0, 100))
    else:
        m.sw(ins.KNOWN + 2 * t, int(rnd.random() < 0.7))
        if enemy:
            m.sw(ins.SIDE + 2 * t, 1)
    return bytes(m.d)


WORDS = (b"Shadow: Doomsday: Permission to attack? Enemy sighted. Help me! Roger, form on my wing. Nephew of the Emperor, "
         b"Kilrathi scum.... I'm hit! Eject, eject! Transmitting data. Excellent, mon ami! Wait for it, commander").split(b" ")


def bounds(b, m):
    """box_of of instruments.draw_sight : pictures of the objects in the memory of the bench."""
    def box_of(i):
        at = (m.w(0x4A26 + 4 * i) & 0xFFFF) * 16 + (m.w(0x4A24 + 4 * i) & 0xFFFF)
        block = bytes(b.mu.mem_read(at, int.from_bytes(b.mu.mem_read(at, 4), "little")))
        return scale.box(block, m.w(0x46DC + 2 * i), m.w(0x4768 + 2 * i) + m.w(0xB1A), m.w(0x47F4 + 2 * i) + m.w(0xB1C),
                         m.w(0x4C0E + 2 * i), m.w(0x4880 + 2 * i), m.w(0x4B82 + 2 * i), (0, 0, 319, 135))
    return box_of


COMMS = os.environ.get("COMMS")


def main(steps=600, seed=1, damage=0):
    rnd = random.Random(seed)
    b = start_state.run()
    o = Original(b)
    locks = start_state.FILE.stem == "lock"
    if locks:
        import test_ai
        test_ai.to_the_point(o, random.Random(1), (-40000, 55000))
    elif start_state.FILE.stem == "fight":                  # (the fight : the radio talks, the message line)
        import test_ai
        test_ai.to_the_point(o, random.Random(1))
    pic, out = Pictures(), start_state.images()["out"]
    opaque = pic.cockpit >= 0
    n, stat = [0], {"logic": 0, "panel": 0, "sight": 0, "images": 0, "late": 0, "blank": 0, "pixels": 0, "boxes": 0, "lines": 0, "messages": 0}
    before, shown, aimed, sighted = [None], [0], [None], [None]
    seen = {}

    def aim(*_):                                            # (0xc144 : entry, then exit)
        aimed[0] = b.dgroup()

    def aim_end(*_):
        if aimed[0] is None or n[0] < 3:
            return
        m, new, aimed[0] = flight.Mem(bytearray(aimed[0]), TABLES), b.dgroup(), None
        lock.step(m)
        sighted[0] = new
        t = m.b(ins.TARGET)
        no_box = t != -1 and m.w(ins.SCREEN_X + 2 * t) & 0xFFFF != ins.HIDDEN and bounds(b, m)(t) is None   # (outside the windows : no symbol)
        for a, size in LOCK:
            if no_box and a in (lock.SYMBOL_X, lock.TURN):
                continue
            u, v = m.d[a:a + size], new[a:a + size]
            if u != v and not (a == lock.TURN and m.w(a) > 359) and not (a == lock.LEAD_X and v == b"\x01\x80"):   # (8001 : before the first)
                stat["logic"] += 1
                say(f"step {n[0]} lock {a:04x} : {v[::-1].hex()} in the original, {u[::-1].hex()} in the model")
        k = m.w(lock.LOCK)
        for k in ["lock" if k == 0 else "counting" if k > 0 else "jammed" if k < -1 else "none"] + ["lead sight"] * (m.w(lock.LEAD_X) != lock.NONE) \
                + ["aligned"] * (m.w(lock.ALIGNED) > 0):
            seen[k] = seen.get(k, 0) + 1
    modes = {}

    def say(*a):
        shown[0] += 1
        if shown[0] <= 40:
            print(" ", *a)

    def new_key(*_):
        fresh[0] = b.r("ax")

    def enter(*_):
        d = bytearray(b.dgroup())
        before[0] = d
        k = d[flight.KEY]
        if fresh[0] and k in (0x31, 0x14, 0x26) and n[0] >= 3:
            m = flight.Mem(bytearray(entry[0]))
            ins.keys(m, k, start_state.images()["skip"])
            acted[k] = acted.get(k, 0) + 1
            for a, size in [(ins.TARGET, 1), (ins.LOCKED, 2), (ins.SLOT + 8, 2), (ins.SLOT_N + 1, 1), (ins.SEEN_N, 1), (ins.POINT, 1)]:
                if m.d[a:a + size] != d[a:a + size]:
                    stat["logic"] += 1
                    say(f"step {n[0]} key {k:02x} {a:04x} : {d[a:a + size][::-1].hex()} in the original, {m.d[a:a + size][::-1].hex()} in the model")
        sp = b.r("ss") * 16 + b.r("sp")
        ip, cs = (int.from_bytes(b.mu.mem_read(sp + k, 2), "little") for k in (0, 2))
        back = cs * 16 + ip
        if back not in hooked:
            hooked.add(back)
            b.mu.hook_add(UC_HOOK_CODE, leave, None, back, back)

    def leave(*_):
        if before[0] is None:
            return
        old, new, before[0] = before[0], b.dgroup(), None
        if old[0x9389] or n[0] < 3 or ins.slot(flight.Mem(bytearray(new))) not in (ins.NAVIGATION, ins.TARGETS, ins.COMMS):
            return
        m = flight.Mem(bytearray(old))
        g_ = flight.Mem(bytearray(new))
        vidcom.load = lambda m_, k: (g_.w(vidcom.MESSAGES + 4 * k), g_.w(vidcom.MESSAGES + 4 * k + 2))   # (the heap : the original's)
        ins.logic(m, out)
        stat["images"] += 1
        modes[ins.slot(m)] = modes.get(ins.slot(m), 0) + 1
        phase = lambda d: (int.from_bytes(d[radio.CLOCK:radio.CLOCK + 4], "little") // 40) % 3
        for a, size in COMPARED:
            u, v = m.d[a:a + size], new[a:a + size]
            if u != v and a in (radio.FIELD + 8, radio.FIELD + 23) and phase(old) != phase(new):
                stat["clock"] = stat.get("clock", 0) + 1          # (the 60 Hz clock past a blink during 0xd584 : read after the start)
            elif u != v:
                stat["logic"] += 1
                say(f"step {n[0]} {a:04x} : {v[::-1].hex()} in the original, {u[::-1].hex()} in the model, before {old[a:a + size][::-1].hex()}")
        mn = flight.Mem(bytearray(new))
        px = np.array(b.scrn()[0], np.uint8)
        scr = ins.Screen(np.where(opaque, pic.cockpit, 0).astype(np.uint8))
        ins.draw_panel(mn, pic, scr, out)
        stat["messages"] += int(any(radio.field_text(mn, k)[0] is not None for k in (0, 1)))
        line = ins.Screen(np.full((200, 320), 255, np.uint8))   # (the message line : each 0xb530 since the last image)
        for colour, text, d in drawn:
            mm = flight.Mem(d)
            band = slice(mm.w(radio.LINE_Y) + mm.w(0xB20), mm.w(radio.LINE_Y) + mm.w(0xB20) + 8)
            one = ins.Screen(np.full((200, 320), 255, np.uint8))
            radio.draw_line(mm, pic.view_font, one, text, colour)
            if colour == mm.b(radio.ERASE) & 0xFF:          # (0xb768 : the old text in 248, then its first 8 lines given back)
                one.px[band] = 255
            else:
                line = one
                stat["lines"] += 1
            kept = one.px.copy()                            # (under the band : on the cockpit until the cockpit is drawn again)
            kept[band] = 255
            residue[kept != 255] = kept[kept != 255]
        drawn.clear()
        scr.px[opaque & (residue != 255)] = residue[opaque & (residue != 255)]
        scr.px[line.px != 255] = line.px[line.px != 255]
        gap = (opaque | (line.px != 255)) & (scr.px != px)
        off = ins.Screen(scr.px.copy())                     # (a light put out : its picture, not quite the cockpit's in PCSHIP.V03)
        for k in range(ins.NLIGHTS):                        # (the fuel's two pictures have holes : the other one under it)
            x, y, on = mn.w(ins.LIGHT_X + 2 * k), mn.w(ins.LIGHT_Y + 2 * k), mn.b(ins.LIGHTS + k)
            if x != -99 and (k == 6 or not on):
                for a in [0x78B, 0x784, 0x78B][0 if k == 6 else 1:3 if on else 2]:
                    off.picture(pic.gauges, mn.b(a + k), x, y)
        gap &= off.px != px
        for k in (4, 5):                                    # (black on the right of a shield's number : depends on the numbers before)
            x, y = (mn.w(ins.FIELDS + 8 * k + 2 * j) for j in (1, 2))
            if x != -99:
                gap[y:y + pic.font[0], x:x + 12] &= (px[y:y + pic.font[0], x:x + 12] != 0) & (scr.px[y:y + pic.font[0], x:x + 12] != 0)
        if not gap.any():
            late[0] = 0
        stat["pixels"] += int(opaque.sum())
        if gap.any() and ins.slot(mn) == ins.TARGETS:       # two flaws of an instrument redrawn at its changes only
            t = mn.b(ins.TARGET)
            x0, y0, x1, y1 = (mn.w(ins.SCREEN + 4 + 2 * j) for j in range(4))
            if t != -1 and mn.w(0x4768 + 2 * t) & 0xFFFF == 0x8001 and not gap[:y0 + 19].any():
                stat["late"] += 1                           # (picture of a target lost : wiped up to 8 images later)
                gap[:] = False
            elif gap[y0 + 12:y0 + 18, x0 + 28:].sum() == gap.sum() and not px[y0 + 12:y0 + 18, x0 + 36:][gap[y0 + 12:y0 + 18, x0 + 36:]].any():
                stat["blank"] += 1                          # (distance wiped with the screen, the same : not drawn again)
                gap[:] = False
                late[0] = 0
            elif not np.delete(gap, np.s_[y0:y0 + 63], 0).any() and not gap[:, :x0 + 1].any() and not gap[:, x0 + 74:].any() and late[0] < 8:
                late[0] += 1                                # (title, picture : drawn again 1 image in 8)
                stat["late"] += 1
                gap[:] = False
        if gap.any():
            stat["panel"] += int(gap.sum())
            ys, xs = np.where(gap)
            say(f"step {n[0]} panel : {gap.sum()} pixels, x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}")
            np.savez(ROOT / "build/data/instr_gap.npz", a=px, b=scr.px)
            if os.environ.get("GAPS"):                      # (GAPS=folder : every image that differs)
                np.savez(f"{os.environ['GAPS']}/p{n[0]}.npz", a=px, b=scr.px)
        mn = flight.Mem(bytearray(sighted[0] or old))       # (the sight is drawn before 0xd584 : target of the step before)
        scr = ins.Screen(np.full((200, 320), 255, np.uint8))
        ins.draw_sight(mn, pic, scr, bounds(b, mn))
        stat["boxes"] += int(np.isin(scr.px, [ins.colour(mn, c) for c in ("unknown", "own", "enemy")]).any())
        gap = ~opaque & (scr.px != 255) & (scr.px != px)        # (a missing line : seen by scripts/render_test.sh ; the ships have the colour of the box too)
        if gap.any():
            stat["sight"] += int(gap.sum())
            if os.environ.get("GAPS"):
                np.savez(f"{os.environ['GAPS']}/s{n[0]}.npz", a=px, b=scr.px)
            ys, xs = np.where(gap)
            say(f"step {n[0]} sight : {gap.sum()} pixels, x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}")

    hooked, entry, fresh, acted, late = set(), [None], [0], {}, [0]
    residue = np.full((200, 320), 255, np.uint8)            # (what the message line left on the cockpit)
    drawn = []                                              # (0xb530 : colour, text, data segment)

    def line_drawn(*_):
        sp = b.r("ss") * 16 + b.r("sp")
        colour, off, seg = (int.from_bytes(b.mu.mem_read(sp + k, 2), "little") for k in (4, 6, 8))
        text = bytes(b.mu.mem_read(seg * 16 + off, 200)).split(b"\0")[0]
        drawn.append((colour & 0xFF, text, bytearray(b.dgroup())))

    def begin(*_):
        n[0] += 1
        if locks and n[0] >= 3:
            m = flight.Mem(bytearray(b.dgroup()), TABLES)
            if n[0] % 45 < 25:
                test_lock.chase(m, rnd) if n[0] % 45 % 12 == 0 else None
            for at, v in test_ai.armoured(m):               # (everybody lasts)
                m.d[at:at + len(v)] = v
            b.mu.mem_write(o.ds, bytes(m.d))
        m = flight.Mem(bytearray(b.dgroup()), TABLES)
        if os.environ.get("LINES") and n[0] >= 3 and m.l(radio.LINE) == 0 and m.w(radio.LINE_TIME) == 0:   # (LINES=1 : random
            # texts on the message line, when there is none : the original draws on the cockpit when the line changes)
            words = [rnd.choice(WORDS) for _ in range(rnd.randint(1, 16))]
            if rnd.random() < 0.2:                          # (a long word, still narrower than the box : no real text has one wider)
                words.insert(rnd.randint(0, len(words)), b"X" * rnd.randint(30, 45))
            text = (b" " * rnd.randint(0, 1) + b" ".join(words))[:rnd.choice([20, 47, 60, 85])]
            m.d[0xC246:0xC246 + len(text) + 1] = text + b"\0"
            m.sw(radio.LINE, 0xC246)
            m.sw(radio.LINE + 2, o.ds >> 4)
            m.sw(radio.LINE_TIME, rnd.choice([1, 3, 10]))
            m.sw(radio.LINE_COLOUR, rnd.choice([15, 0x47]))
            b.mu.mem_write(o.ds, bytes(m.d))
        if damage and n[0] >= 3 and n[0] % 5 == 0:
            b.mu.mem_write(o.ds, hurt(b.dgroup(), rnd, damage > 1 and n[0] == 5))
        entry[0] = b.dgroup()

    b.mu.hook_add(UC_HOOK_CODE, begin, None, o.lin(0x6658), o.lin(0x6658))
    b.mu.hook_add(UC_HOOK_CODE, aim, None, o.lin(0xC144), o.lin(0xC144))
    b.mu.hook_add(UC_HOOK_CODE, aim_end, None, o.lin(0xC3C7), o.lin(0xC3C7))
    b.mu.hook_add(UC_HOOK_CODE, enter, None, o.lin(0xD584), o.lin(0xD584))
    b.mu.hook_add(UC_HOOK_CODE, line_drawn, None, o.lin(0xB530), o.lin(0xB530))
    b.mu.hook_add(UC_HOOK_CODE, new_key, None, o.lin(0x669A), o.lin(0x669A))
    t0 = b.ticks
    while n[0] < steps and b.ticks < t0 + 10 * steps and b.done is None:
        if b.ticks % 60 == 0:
            b.press(rnd.choice(["up", "down", "left", "right", ".", ",", "+", "-", "backspace"]), rnd.randint(8, 36))
        if b.ticks % 60 == 40:
            m = flight.Mem(bytearray(b.dgroup()))
            if COMMS and rnd.random() < 0.15:               # (COMMS=1 : the VID-COM : the Caernarvon locked, C, digits)
                b.mu.mem_write(o.ds + ins.TARGET, b"\2")
                b.mu.mem_write(o.ds + ins.LOCKED, b"\1\0")
            b.press(rnd.choice(["t", "t", "l"] + (["n"] * 2 if ins.slot(m) != 5 else []) + (["c", "c", "1", "2", "3"] if COMMS else [])), 14)
        if locks and b.ticks % 75 == 10:
            b.press(rnd.choice(["w", "g", "enter", "enter"]), 14)
        b.tick()
    print("keys", {f"{k:02x}": v for k, v in acted.items()})
    print(f"{n[0]} steps, {stat['images']} images (modes of the screen {modes}), {stat['boxes']} boxes, {stat['lines']} with the message line, {stat['messages']} with a message of a screen : {stat['logic']} words "
          f"different ({stat.get('clock', 0)} : the clock past a blink during 0xd584), {stat['panel']} pixels of the cockpit of {stat['pixels']}, {stat['sight']} of the sight and box ({stat['late']} images : picture late ; {stat['blank']} : distance blank)")
    print("lock :", seen)
    return 1 if stat["logic"] or stat["panel"] or stat["sight"] else 0


if __name__ == "__main__":
    sys.exit(main(*[int(a) for a in sys.argv[1:]]))
