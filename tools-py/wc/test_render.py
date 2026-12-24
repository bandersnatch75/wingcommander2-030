#!/usr/bin/env python3
# Pixels of the flight's display (src/fly.s, -DRENDT=1) against the original's screen, on the same states :
#   test_render.py case [STEPS [EVERY [SEED [DAMAGE]]]] : the first flight of the campaign run in the bench with random keys (the other
#     ships there) ; one step in EVERY : the state -> emu/hd/RENDT.IN, the original's screen -> build/data/rendt.npz
#     (data of the player's copy : never distributed)
#   test_render.py compare : emu/hd/RENDT.OUT : pixels (RGB565) : the whole front view, the windows of the others. The message line : its text at FF00 of the state ; the ship that talks (its brackets) : in the head. The target screen, that the
#     original draws again 1 image in 8 only : as drawn by the model (instruments.py). Left : a pixel here and there in a turned ship (a flag the
#     driver keeps from an image to the next : here one step in EVERY is drawn ; EVERY = 1 : none) ; shots/render_gap.png : the worst image, both versions and the gaps.
#   STATE=lock : in the first fight of the fifth series instead (start_state.STATES) : the cockpit's instruments there are those of
#     the model (instruments.py, checked by test_instruments.py : without the messages of the original).
# Run by scripts/render_test.sh.
import os
import random
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import bench
import flight as f
import instruments
import lock
import radio
import start_state
import state68
from container import blocks
from images import collection, image
from test_flight import Original, TABLES
from test_instruments import Pictures, hurt
from unicorn import UC_HOOK_CODE

ROOT = Path(__file__).resolve().parents[2]
CASE, OUTPUT, SCREENS = ROOT / "emu/hd/RENDT.IN", ROOT / "emu/hd/RENDT.OUT", ROOT / "build/data/rendt.npz"
G = ROOT / "orig/gog/GAMEDAT"
start_state.use(os.environ.get("STATE", "start"))
COMMS = os.environ.get("COMMS")
LOCKS = start_state.FILE.stem == "lock"
OUTSIDE = os.environ.get("OUTSIDE")                      # (OUTSIDE=1 : F5-F9 instead of F2-F4 : the views from outside, views.py ; STATE=lock :
                                                        #  missiles fired too, the missile camera)
JUMPS = start_state.FILE.stem == "jump"                 # (STATE=jump : the player in a Broadsword presses J : the view from outside, 13)
SIGHT = (lock.SYMBOL_X, lock.SYMBOL_Y, lock.LEAD_X, lock.LEAD_Y, lock.ALIGNED)     # (wiped at the end of the step)
EDGE = [(8, 0)] if LOCKS else [(143, 311)] if JUMPS else [(8, 0), (16, 319), (75, 319), (23, 319)]  # one pixel of the cockpits at the edge of the windows (y, x), black in the original


def flames(s):
    """Number of engine flames (objects of type 7) on the screen."""
    w = lambda a: int.from_bytes(s[a:a + 2], "big")
    return sum(w(0x64AA + 2 * i) == 7 and w(0x4C9A + 2 * i) and w(0x4768 + 2 * i) != 0x8001 for i in range(70))


def to_the_field(o, k=2):
    """The player put in sector k (mission 1 : its asteroids), the original run until he is in the area and asteroids are there."""
    import fields
    import mission
    m = f.Mem(o.b.dgroup(), TABLES)
    m.svec(f.POS, m.vec(mission.sector(k) + 0x1F))
    o.b.mu.mem_write(o.ds, bytes(m.d))
    for _ in range(600):
        o.b.tick()
        m = f.Mem(o.b.dgroup(), TABLES)
        if m.w(fields.FIELD) and m.w(fields.NUMBER) >= 3:
            return
    raise AssertionError("never in the area")


def lit(m, pictures, px):
    """Per light : 1 if the original's screen shows one of its pictures where they are not the cockpit's colours (0x957d draws a light
    once its state has changed since the cockpit was drawn : the history of the state is not in it)."""
    out = bytearray(7)
    if m.w(0x9389):
        return bytes(out)
    for k in range(instruments.NLIGHTS):
        x, y = m.w(instruments.LIGHT_X + 2 * k), m.w(instruments.LIGHT_Y + 2 * k)
        if x == -99:
            continue
        for a in (instruments.LIGHT_OFF, instruments.LIGHT_ON):
            one = instruments.Screen(np.full((200, 320), 255, np.uint8))
            one.picture(pictures.gauges, m.b(a + k), x, y)
            mark = (one.px != 255) & (pictures.cockpit >= 0) & (one.px != np.where(pictures.cockpit >= 0, pictures.cockpit, 0))
            if mark.any() and (px[mark] == one.px[mark]).mean() > 0.5:
                out[k] = 1
    return bytes(out)


def case(steps, every, seed, damage):
    rnd = random.Random(seed)
    b = start_state.run()
    o = Original(b)
    if LOCKS:
        import test_ai
        import test_lock
        test_ai.to_the_point(o, random.Random(1), (-40000, 55000))
    elif JUMPS:
        import test_jumps
        test_jumps.jump_setup(o)
    elif os.environ.get("FIELD"):                           # (FIELD=1 : the player in the area of asteroids of the second point)
        to_the_field(o)
    out, sight = start_state.images()["out"], [None]
    pictures, late = Pictures(), [0]
    ever = bytearray(7)                                     # (the lights lit since the start)
    states, screens, palettes, n, aimed, talking, lines, fields = [], [], [], [0], [bytes(8)], [None], [0], [0]
    seen = []                                               # (0x42f60 for objects 0-67 : weapons.seen, the boxes from the bench)

    def sight_end(*_):                                      # (the sight is drawn before the choice of the target, the radio's talk)
        sight[0] = m = f.Mem(bytearray(b.dgroup()), None)
        talker = m.w(radio.TALKER) & 0xFF if m.w(radio.LINE_TIME) and m.w(radio.TALKER) != -1 else -1
        aimed[0] = struct.pack(">hhhh", m.b(lock.TARGET), m.w(0x46D8), int(lock.boxed(m)), talker)

    flash = [b"\0\0"]

    def drawing(*_):                                        # (B8, the flash of a jump : cleared by the drawing, 0x7139 : as it was there)
        flash[0] = bytes(b.mu.mem_read(o.ds + 0xB8, 2))

    def begin(*_):
        n[0] += 1
        if n[0] > 2 and n[0] % every == 0:
            d = bytearray(b.dgroup())
            if sight[0] is not None:
                for a in SIGHT:
                    d[a:a + 2] = sight[0].d[a:a + 2]
            d[0xFF00:0xFF5A] = bytes(90)                        # (the PC's stack there : no text)
            d[0xB8:0xBA] = flash[0]
            if int.from_bytes(d[0x9389:0x938B], "little") in (0, 1, 2, 3, 5, 7, 8, 13, 15):
                off, seg = struct.unpack_from("<HH", d, 0x898)      # (the message line's text drawn last (898, while its band
                shown = struct.unpack_from("<H", d, 0x918)[0]        #  is saved : 918) : at FF00)
                text = bytes(b.mu.mem_read(seg * 16 + off, 120)).split(b"\0")[0] if shown and off | seg else b""
                if int.from_bytes(d[0x9389:0x938B], "little") in (5, 7, 8, 15):    # (the views from outside : the text now, 894, drawn
                    off, seg = struct.unpack_from("<HH", d, 0x894)                  #  at each image by 0x717a ; a view's change ends it)
                    text = bytes(b.mu.mem_read(seg * 16 + off, 120)).split(b"\0")[0] if off | seg else b""
                if int.from_bytes(d[0x9389:0x938B], "little") == 13:   # (the line : not in the jump's view ; the views from outside : 0x7139 draws it)
                    text = b""
                d[0xFF00:0xFF5A] = text[:89].ljust(90, b"\0")
                lines[0] += bool(text)
                fields[0] += any(radio.field_text(f.Mem(bytearray(d)), k)[0] is not None for k in (0, 1))
                talking[0] = (talking[0] or 0) + (aimed[0][6:8] != b"\xff\xff")
                px = np.array(b.scrn()[0], np.uint8)
                now = lit(f.Mem(bytearray(d)), pictures, px)    # (the lights the original has drawn : fly.s lt_last)
                ever[:] = bytes(a | b_ | (c != 0) for a, b_, c in zip(ever, now, d[instruments.LIGHTS:instruments.LIGHTS + 7]))
                d[0xFF60:0xFF67] = ever
                states.append(aimed[0] + state68.convert(bytes(d)))
                seen.append(seen_all(o, d))
                m = f.Mem(bytearray(d))
                if LOCKS and not m.w(0x9389):
                    scr = instruments.Screen(np.where(pictures.cockpit >= 0, pictures.cockpit, 0).astype(np.uint8))
                    instruments.draw_panel(m, pictures, scr, out)
                    instruments.draw_lights(m, pictures, scr, ever)
                    if text:                                # (the message line over it : radio.py)
                        line = instruments.Screen(np.full((200, 320), 255, np.uint8))
                        m.sl(radio.LINE, 1)
                        radio.draw_line(m, pictures.view_font, line, text)
                        scr.px[line.px != 255] = line.px[line.px != 255]
                    px = np.where(pictures.cockpit >= 0, scr.px, px)
                elif not m.w(0x9389) and instruments.slot(m) == instruments.TARGETS:
                    scr = instruments.Screen(px.copy())     # (the original is up to 8 images late : the model instead)
                    instruments.draw_target(m, pictures, scr)
                    late[0] += int((scr.px != px).any())
                    px = scr.px
                screens.append(px)
                palettes.append(start_state.rgb565(b.dac))
        if LOCKS and n[0] > 2:
            m = f.Mem(bytearray(b.dgroup()), TABLES)
            if n[0] % 45 < 25 and n[0] % 45 % 12 == 0:
                test_lock.chase(m, rnd)
            for at, v in test_ai.armoured(m):
                m.d[at:at + len(v)] = v
            b.mu.mem_write(o.ds, bytes(m.d))
        if damage == 3 and n[0] % 7 == 0:                   # (lights of the hits)
            b.mu.mem_write(o.ds + 0xBD7E + 6 * rnd.randint(0, 5), b"\x38\0")
        if damage in (1, 2) and n[0] >= 3 and n[0] % 5 == 0:
            b.mu.mem_write(o.ds, hurt(b.dgroup(), rnd, damage > 1 and n[0] == 5))
    at = 0x736D if JUMPS else 0x6658                         # (the frame : the keys' function is not called during a jump)
    b.mu.hook_add(UC_HOOK_CODE, begin, None, o.lin(at), o.lin(at))
    b.mu.hook_add(UC_HOOK_CODE, sight_end, None, o.lin(0xC3C7), o.lin(0xC3C7))
    b.mu.hook_add(UC_HOOK_CODE, drawing, None, o.lin(0x7139), o.lin(0x7139))
    if damage == 3:                                         # (ships in front of the player, missiles ; he shoots)
        import test_weapons
        b.press("t", 8)
        for _ in range(40):
            b.tick()
        test_weapons.place(o, rnd, weak=False)
    t0 = b.ticks
    while n[0] < steps and b.ticks < t0 + 10 * steps and b.done is None:
        if JUMPS and b.ticks == t0 + 60:                     # (8F1 past 8 : the view from outside)
            b.press("j", 8)
        quiet = JUMPS and t0 <= b.ticks < t0 + 90            # (J new only while no other key repeats, 0x6684)
        if b.ticks % 23 == 0 and not quiet:
            b.press(rnd.choice(["up", "down", "left", "right", ".", ",", "+", "-", "backspace"]), rnd.randint(8, 50))
        if damage == 3 and b.ticks % 19 == 0:
            b.press(rnd.choice(["space", "space", "enter"]), rnd.randint(4, 40))
        if b.ticks % 170 == 0 and not quiet:
            keys = ["f1", "f5", "f6", "f7", "f8", "f9"] if OUTSIDE else ["f1", "f1", "f2", "f3", "f4"]
            b.press(rnd.choice(keys) if not LOCKS or OUTSIDE or b.ticks % 1700 == 0 else "f1", 12)
        if b.ticks % 60 == 40 and not quiet and not (COMMS and b.dgroup()[0x46A6 + 8 + 2 * b.dgroup()[0x46BF]] == 4):
            d = b.dgroup()
            b.press(rnd.choice(["t", "t", "l"] + (["n"] if d[0x46AE + 2 * d[0x46BF]] != 5 else [])), 14)
        if COMMS and b.ticks % 45 == 20:                    # (COMMS=1 : the VID-COM : the Caernarvon locked, C, its options)
            d = b.dgroup()                                  # (open : an option now and then, else C)
            if d[0x46A6 + 8 + 2 * d[0x46BF]] == 4:
                if rnd.random() < 0.4:
                    b.press(rnd.choice(["1", "1", "2", "3"]), 14)
            else:
                b.mu.mem_write(o.ds + 0x6FF4, b"\2")
                b.mu.mem_write(o.ds + 0x46D8, b"\1\0")
                b.press("c", 14)
        if LOCKS and b.ticks % 75 == 10:
            b.press(rnd.choice(["w", "g", "enter", "space"]), 14)
        b.tick()
    CASE.write_bytes(b"".join(states))
    np.savez_compressed(SCREENS, screens=np.array(screens), palettes=np.array(palettes), seen=np.array(seen), views=[int.from_bytes(s[0x9391:0x9393], "big") for s in states],
                        flames=[flames(s[8:]) for s in states],
                        locks=[(s[4 + 1], int.from_bytes(s[8 + a:10 + a], "big")) for s in states for a in (0x46CF,)])
    print(f"{len(states)} states of the original ({lines[0]} with the message line, {talking[0] or 0} with a ship that talks, {fields[0]} with a message of a screen), {n[0]} steps ; {late[0]} target screens late in the original")


def seen_all(o, d):
    """0x42f60 for objects 0-67 (weapons.seen with the images of the bench) : 1 seen, 0 hidden, 3 projected but its box outside the
    window, 2 not compared (types below 8 : never asked by the game ; no images)."""
    import test_weapons
    import weapons
    weapons.box_of = test_weapons.bench_box(o)
    m = f.Mem(bytearray(d))
    out = []
    for i in range(68):
        if m.w(f.TYPE + 2 * i) < 8 or m.l(0x4A24 + 4 * i) == 0:
            out.append(2)
        else:
            out.append(1 if weapons.seen(m, i) else 3 if m.w(weapons.SCREEN_X + 2 * i) != f.m16(weapons.HIDDEN) else 0)
    weapons.box_of = None
    return out


def compare_seen(z):
    """RENDT.SEE (fly.s : w_seen after each image) against the model's."""
    see = ROOT / "emu/hd/RENDT.SEE"
    if "seen" not in z or not see.exists():
        return 0
    want = z["seen"]
    got = np.frombuffer(see.read_bytes(), np.uint8)[:want.size].reshape(-1, 68) != 0
    use = want != 2
    bad = int((use & (got != (want == 1))).sum())
    off = int((want == 3).sum())
    print(f"0x42f60 : {int(use.sum())} objects asked ({off} projected but outside the window), {bad} different")
    if bad:
        k, i = map(int, np.argwhere(use & (got != (want == 1)))[0])
        print(f"   ex. image {k}, object {i} : 68030 {int(got[k, i])}, model {int(want[k, i])}")
    see.unlink()
    return 1 if bad else 0


def compare():
    z = np.load(SCREENS)
    bad_seen = compare_seen(z)
    screens, views = z["screens"], z["views"]
    data = OUTPUT.read_bytes() if OUTPUT.exists() else b""
    px = 1 if os.environ.get("RENDT8") else 2               # (RENDT8=1 : the TT's program, indexes : compared by their colours in the original's palette)
    if len(data) != len(screens) * 64000 * px:
        print(f"RENDT.OUT : {len(data)} bytes, {len(screens) * 64000 * px} expected")
        return 1
    pals = z["palettes"]                                    # (the original's colours at each image : flashes, lights)
    if px == 1:
        idx = np.frombuffer(data, np.uint8).reshape(-1, 200, 320)
        got = np.stack([pals[k][idx[k]] for k in range(len(idx))])
    else:
        got = np.frombuffer(data, ">u2").reshape(-1, 200, 320)
    bl = blocks((G / start_state.cockpit()[0]).read_bytes())
    windows = [image(bl[v][3], collection(bl[v][3])[0])[0] < 0 for v in range(4)]
    cockpit = ~windows[0]
    for w in windows:
        for at in EDGE:
            w[at] = False
    windows += [np.ones_like(cockpit)] * 12             # (4 to 15, from outside : the whole screen, its black bands too)
    worst, total, drawn, bad = (0, 0), 0, 0, 0
    panel = 0
    import hand                                             # (the pilot's hand : the original runs without EMS here, its model drawn
    cases = CASE.read_bytes()                               #  on its screens, the front view : hand.py, checked against it with EMS)
    size = len(cases) // len(screens)
    pics, picture = hand.pictures(), image(bl[0][3], collection(bl[0][3])[0])[0]
    screens = screens.copy()
    for k, v in enumerate(views):
        st = cases[k * size + 8:(k + 1) * size]
        if v == 0 and not os.environ.get("NO_HAND"):      # (NO_HAND=1 : a control, the hand left out : gaps)
            sw = lambda a: int.from_bytes(st[a:a + 2], "big", signed=True)
            box = struct.unpack_from("<6h", st, hand.BOX)
            hand.draw(screens[k], picture, box, hand.pose(sw(0x440E), sw(0x4410)), pics,
                      [[sw(a + 2 * j) for j in range(4)] for a in (0xB45C, 0xB470)])
    for k, (s, v) in enumerate(zip(screens, views)):
        pal16 = pals[k]
        area = cockpit.copy() if v == 0 else np.zeros_like(cockpit)
        panel += int(area.sum())
        area |= windows[v]
        total += windows[v].sum()
        drawn += (windows[v] & (s != 248)).sum()
        gap = (got[k] != pal16[s]) & area
        bad += gap.sum()
        worst = max(worst, (int(gap.sum()), k))
        if gap.any():
            ys, xs = np.where(gap)
            print(f"  image {k} (view {v}) : {gap.sum()} pixel(s) different, x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}")
    counts = np.bincount(views, minlength=16)
    print(f"{len(screens)} images, views {counts[:4].tolist() + [f'{v}: {counts[v]}' for v in range(4, 16) if counts[v]]} : {total} pixels of the windows, {drawn} "
          f"not empty space : {bad} different ; {panel} of the front cockpit ; {(z['flames'] > 0).sum()} images with "
          f"engine flames ({z['flames'].sum()})")
    from PIL import Image
    k = int(os.environ.get("IMAGE", worst[1]))            # (IMAGE=n : that one ; KEEP=1 of render_test.sh, then compare alone)
    pal16 = pals[k]
    def rgb(p):
        return np.stack([(p >> 11 & 31) << 3, (p >> 5 & 63) << 2, (p & 31) << 3], -1).astype(np.uint8)
    gap = np.zeros((200, 320, 3), np.uint8)
    gap[(got[k] != pal16[screens[k]]) & (windows[views[k]] | (cockpit & (views[k] == 0)))] = 255
    Image.fromarray(np.concatenate([rgb(pal16[screens[k]]), rgb(got[k].astype(int)), gap], 1)).save(ROOT / "shots/render_gap.png")
    return 1 if bad or bad_seen else 0


if __name__ == "__main__":
    if sys.argv[1] == "case":
        case(*[int(sys.argv[2 + k]) if len(sys.argv) > 2 + k else v for k, v in enumerate((300, 5, 1, 0))])
    else:
        sys.exit(compare())
