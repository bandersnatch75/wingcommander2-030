#!/usr/bin/env python3
# Test of src/loop.i (68030) against the Python model (loop.py, itself checked against WC2.EXE by test_loop.py) :
#   test_loop68.py case [N [STEPS [SEED]]] : N random states per function, then a flight of STEPS steps with random keys, from
#     the state of the first flight -> emu/hd/LOOPT.IN (data of the player's copy : never distributed)
#   test_loop68.py compare : reads emu/hd/LOOPT.OUT (LOOPT.PRG in Hatari) : the WHOLE state (64 KB) after each case, after
#     each step. Run by scripts/loop68_test.sh.
import os
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ai
import flight as f
import instruments
import lock
import loop
import mission
import fields
import radio
import state68
import vidcom
import start_state
import test_lock                                            # (before test_ai, which changes test_weapons.battle)
import test_ai
import test_weapons
import weapons
test_weapons.FUNCTIONS = {**test_weapons.WEAPONS, **test_weapons.FUNCTIONS}
from test_loop import FUNCTIONS, KEYS, random_flames, random_state, random_old_flames

ROOT = Path(__file__).resolve().parents[2]
CASE, OUTPUT, ARGS = ROOT / "emu/hd/LOOPT.IN", ROOT / "emu/hd/LOOPT.OUT", ROOT / "build/data/loopt.txt"
TABLES = f.Tables.from_exe((ROOT / "orig/gog/WC2.EXE").read_bytes())
NAMES = ["timers", "camera", "projection", "scenery", "scenery, start", "shields", "energy", "instruments", "key of the instruments",
         "flames", "objects attached", "create", "remove", "script", "animations", "force", "twist", "aim", "fire", "fire, guns",
         "fire, missile", "weapon lost", "damage", "systems", "systems, player", "destroy", "blast", "death", "hit of an asteroid",
         "collision", "objects", "lock", "engine heard", "radio queue", "radio say", "radio ask", "radio tick", "radio face",
         "radio talk end", "message weapons", "message system", "message field", "message blank"]
AI_FIRST = 101                                              # operations of src/ai.i : ops_ai of loop_t.s
AI_NAMES = {k: 1 + n for n, k in enumerate(("reaction", "choice of a target", "target of the order", "situation", "formation", "turrets",
                                            "tail turrets", "type 14", "type 1", "big ship", "gunboat", "shooting", "place of a pilot"))}
AI_NAMES.update({"turrets, torpedoes": 6, "shooting, aimed": 12, "strike": 16})
AI_NAMES.update({k: 10 for k in test_ai.ONE if k.startswith("big ship,")})
AI_NAMES.update({k: 14 for k in test_ai.ONE if k.startswith("order ")})
AI_NAMES.update({"music": 17, "music of a kill": 18, "launch": 19})
AI_NAMES.update({k: 15 for k in test_ai.ONE if k.startswith("manoeuvre ")})
test_ai.REGISTER["di"] = 0
MS_FIRST = 201                                              # operations of src/mission.i : ops_ms of loop_t.s
MS_NAMES = {k: n for n, k in enumerate(("mission, enter", "mission, next wave", "mission, wave over", "mission, sector check",
                                        "mission, pending", "areas, check", "areas, follow"))}
VC_FIRST = 301                                              # operations of src/vidcom.i : ops_vc of loop_t.s
VC_NAMES = {k: n for n, k in enumerate(("vidcom, recipient", "vidcom, message", "vidcom, refresh", "vidcom, open", "vidcom, choose",
                                        "vidcom, send", "vidcom, objectives", "vidcom, key", "vidcom, landing"))}
JP_FIRST = 401                                              # operations of src/jumps.i : ops_jp of loop_t.s
JP_NAMES = {k: n for n, k in enumerate(("jump out", "jump in", "jump, arrive", "jump, end of life", "jump, key J", "jump, player",
                                        "autopilot, key A", "player death"))}
import test_eject                                           # noqa : E402 (the ejections : random battles, as test_weapons')
import eject                                                # noqa : E402
test_weapons.FUNCTIONS.update({
    "eject, wingman": test_eject.FUNCTIONS["eject, wingman"], "eject, pod": test_eject.FUNCTIONS["pod"],
    "eject, destroy": test_eject.FUNCTIONS["destroy, may eject"],
    "eject, end of life": test_eject.FUNCTIONS["timers, ejected"],
    "eject, key E": (0, lambda m, r: (test_eject.keys(m, r), [])[1], lambda m, a: eject.key(m))})
EJ_OPS = {"eject, wingman": JP_FIRST + 8, "eject, pod": JP_FIRST + 9, "eject, key E": JP_FIRST + 10}
VW_FIRST = 501                                              # operations of src/views.i : ops_vw of loop_t.s
import test_views                                           # noqa : E402 (the views from outside)
import views                                                # noqa : E402
test_weapons.FUNCTIONS.update(test_views.LOOP68)
VW_OPS = {"views, change": VW_FIRST, "views, next": VW_FIRST + 1, "views, key": VW_FIRST + 2}
OPS = dict({k: 1 + n for n, k in enumerate(NAMES)}, **{k: AI_FIRST + n - 1 for k, n in AI_NAMES.items()},
           **{k: MS_FIRST + n for k, n in MS_NAMES.items()}, **{k: VC_FIRST + n for k, n in VC_NAMES.items()},
           **{k: JP_FIRST + n for k, n in JP_NAMES.items()}, **EJ_OPS, **VW_OPS)
OPS.update({"eject, destroy": OPS["destroy"], "eject, end of life": OPS["timers"], "views, camera": OPS["camera"]})
f.CAMPAIGN = int(os.environ.get("CAMPAIGN") or 0)               # (1 : Special Operations 1's rules, as LOOPT -DFL_CAMPAIGN=1)
ONLY = os.environ.get("ONLY", "")                           # (functions whose name contains it ; "ai" : those of the AI)
NAMES = [k for k in OPS if (k in AI_NAMES if ONLY == "ai" else ONLY in k)]
# registers of the functions of src/weapons.i, from the arguments of test_weapons.py : d0-d7, a0, a1
REGISTERS = {"music of a kill": lambda a: a[::-1], "create": lambda a: [a[3], a[2], a[1]], "force": lambda a: [a[2]] + [0] * 7 + a[:2], "twist": lambda a: [a[2]] + [0] * 7 + a[:2],
             "aim": lambda a: [a[0]] + [0] * 7 + [a[2]], "damage": lambda a: a[1:] + [0] * 5 + a[:1],
             "shooting": lambda a: [0] * 6 + a, "shooting, aimed": lambda a: [0] * 6 + a,
             "place of a pilot": lambda a: [0, a[0]] + [0] * 7 + a[1:],
             "systems": lambda a: [0, 0, 0, a[0], a[3], a[1], a[4], a[2]]}
FLAMES_MAX = 32768                                          # (room for the tables in loop_t.s)
FLIGHT = 64                                                 # operation
FROM = os.environ.get("FROM", "start")                     # (the flight : from a fight of start_state.STATES, its ships with their AI)
FIGHT = FROM != "start"
start_state.use(FROM)
POINTS = start_state.images()                               # navigation points : "skip", "out"
loop.OUT = POINTS["out"]                                    # (the navigation cross, the autopilot)
loop.flames_of = start_state.flame_tables()


def random_instruments(m, rnd):
    """What the instruments read, around the ships of random_state."""
    for i in range(10):
        k = 2 * i
        m.sw(f.TYPE + k, rnd.choice([12, 12, 13, 14, 11, 0]))
        m.sw(f.STATE + k, rnd.choice([-1, -1, 1, 9]))
        m.sw(f.SIDE + k, rnd.choice([0, 0, 1]))
        m.sw(f.W641E + k, rnd.choice([0x30, 0x30, 0x3D, 0x2C]))
        m.sw(loop.DEPTH + k, rnd.choice([0, 5000, 5000, 12000, 0xC000, rnd.randint(0, 30000)]))
        m.sw(0x6EC8 + k, rnd.choice([0, 6]))
        m.sw(0x6EDC + k, rnd.randint(0, 2))
        m.sw(0x6E1E + k, rnd.randint(0, 2))
        m.sw(instruments.KNOWN + k, rnd.randint(0, 1))
        m.sb(instruments.TARGET + i, rnd.choice([-1, 0, 1, 2, 3, 5]))
    m.sb(instruments.TARGET, rnd.choice([-1, 1, 2, 3, 5, 9]))
    m.sw(instruments.LOCKED, rnd.choice([0, 0, 1]))
    m.sw(0x441C, rnd.randint(0, 2))
    m.sw(0xB1D4, rnd.randint(0, 2))
    m.sw(loop.VIEW, rnd.choice([0, 0, 0, 2]))
    m.sw(instruments.PULSE, rnd.randint(0, 7))
    m.sw(loop.STEPS, rnd.randint(-100, 100))
    m.sw(instruments.SLOT + 8, rnd.choice([3, 5]))
    m.sb(loop.POINT, rnd.randint(0, 5))
    m.sw(0x8A80, rnd.randint(0, 1))
    if rnd.random() < 0.4:                                  # (the centre screen just changed : 0x2a020 ; the wingman's target, 4696 ;
        import radio                                        #  a target not shown, 70A8 / 70D0 ; the lock's words)
        m.sw(radio.SLOT_SHOWN + 2, rnd.choice([0, 1, 4, 5]))
    m.sw(0x4696, rnd.choice([0, 0, 0, 1]))
    m.sw(0x468B, rnd.choice([-1, 1, 2, 9]))
    for i in range(10):
        m.sw(0x70A8 + 2 * i, rnd.choice([0, 0, 1]))
        m.sw(0x70D0 + 2 * i, rnd.choice([0, 0x14, 0x20, 0x27, 0x28, 0x30]))
    for k in range(0x14, 0x28):
        m.sw(0xA8C + 2 * k, rnd.choice([0, 1]))
    m.sw(0x46CF, rnd.choice([-1, -1, 0, 3]))
    m.sw(0x46CD, rnd.choice([0, 1]))
    m.sw(0x46D6, rnd.choice([0, 1]))
    if rnd.random() < 0.3:                                  # (inside an area : a real one, its places free)
        a = fields.FIELDS + 20 * rnd.randrange(7)
        m.sw(loop.ASTEROIDS, a)
        m.sw(a, rnd.choice([5, 6]))
        m.svec(a + 2, [c + (rnd.randint(-4000, 4000) << 8) for c in m.vec(f.POS)])
        m.sw(a + 0xE, rnd.randint(1000, 8000))
        m.d[fields.PLACES:fields.PLACES + 20] = b"\xff" * 20
    else:
        m.sw(loop.ASTEROIDS, 0)
    m.sb(0x67C0, rnd.randint(0, 100))
    m.sw(0x6306, rnd.randint(0, 20))
    m.sl(f.FUEL, rnd.randint(0, m.l(f.CLASSES + 0x22)))
    if rnd.random() < 0.5:                                  # (no enemy near, the point far : autopilot)
        m.sw(f.SIDE, 0)
        for i in range(1, 10):
            m.sw(f.SIDE + 2 * i, 0)


def radio_state(m, rnd):
    """Random state of the radio (test_radio.state), with or without expanded memory and speech -> the registers : d0, d1."""
    import test_radio
    os.environ.pop("BENCH_EMS", None)
    test_radio.state(m, rnd, None)
    on = rnd.choice([0, 1, 1])
    m.sw(radio.EMS, on)
    m.sw(radio.SPEECH, on and rnd.choice([0, 1, 1]))
    m.sw(0x730, 0xFFFA)
    m.sw(0x732, rnd.choice([4000, 0]))
    m.sw(0x7B74, rnd.randint(0, 3))
    if m.w(radio.FACE_OF) != -1 and rnd.random() < 0.7:
        m.sl(radio.FACE, radio.FACE_ON)
        m.sl(radio.STATIC, rnd.choice([0, radio.FACE_ON]))
    else:
        m.sl(radio.FACE, 0)
    return [rnd.choice([0] + list(range(1, 10))), rnd.randint(0, 0x1C)] + [0] * 8


def message_state(m, rnd):
    """Random state of the screens' messages (test_messages.state) -> the registers : d0, d1, a0 (an offset of the state)."""
    import test_messages
    test_messages.state(m, rnd)
    m.sb(0x46BE, 0)                                         # (no mode pushed on the screens : test_messages.state's slots)
    m.sb(0x46BF, 0)
    return [rnd.randint(0, 1) if rnd.random() < 0.5 else rnd.choice([0x47, 0x2A]), rnd.choice([3, 5, 8, -1]) & 0xFFFF] + [0] * 6 \
        + [rnd.choice(test_messages.TEXTS), 0]


SUFFIX = (b" HIT", b" FIXD")
MESSAGES = {"message weapons": lambda m, a: radio.say_weapons(m, radio.cstr(m, a[0][8]), a[0][0], f.m16(a[0][1])),
            "message system": lambda m, a: radio.say_weapons(m, radio.cstr(m, m.w(0x79D6 + 2 * (a[0][0] % 9))) + SUFFIX[a[0][1] & 1],
                                                             m.b(0x8A86) & 0xFF, (5, 8)[a[0][1] & 1]),
            "message field": lambda m, a: radio.field_of(m, a[0][0] & 1),
            "message blank": lambda m, a: radio.blank(m, a[0][0] & 1)}


RADIO = {"radio queue": lambda m, a: radio.queue(m), "radio say": lambda m, a: radio.say(m, a[0][0], a[0][1]),
         "radio ask": lambda m, a: radio.ask(m, a[0][1], a[0][0]), "radio tick": lambda m, a: radio.tick(m),
         "radio face": lambda m, a: radio.face(m), "radio talk end": lambda m, a: radio.talk_end(m)}


def run_instruments(m, a):
    instruments.logic(m, POINTS["out"])


def run_key(m, a):
    instruments.keys(m, (0x31, 0x14, 0x26)[a[0] % 3], POINTS["skip"])


def states(n, seed):
    """Yields (name, operation, number, model before, what to run) for the functions."""
    rnd = random.Random(seed)
    d0 = start_state.state()
    real = bytes(d0)
    ships = [0]
    for c in range(1, 15):                                  # (records of classes : the loaded one, varied)
        r, r0 = f.CLASSES + f.RECORD * c, f.CLASSES
        d0[r:r + f.RECORD] = d0[r0:r0 + f.RECORD]
        ships.append(c)
    for _ in range(n):
        for name in NAMES:
            op = OPS[name]
            m = f.Mem(d0, TABLES)
            if name in test_weapons.FUNCTIONS or name == "systems, player":     # a random battle ; number : the registers
                yield name, op, *battle(f.Mem(real, TABLES), name, rnd)
                continue
            if name in VC_NAMES:
                yield name, op, *vidcom_state(name, rnd)
                continue
            if name in JP_NAMES:
                yield name, op, *jump_state(name, rnd)
                continue
            if name in MS_NAMES or name.startswith("areas"):
                yield name, op, *mission_state(name, rnd)
                continue
            if name == "lock":
                m = f.Mem(real, TABLES)
                test_lock.battle(m, rnd)
                yield name, op, [0] * 10, m, lambda m, _: lock.step(m)
                continue
            random_state(m, rnd, ships)
            intel_slots(m, rnd)
            for i in range(10, loop.NVIEW):                 # (ships : objects 0 to 9 only, as in the game)
                if m.w(f.TYPE + 2 * i) >= 12:
                    m.sw(f.TYPE + 2 * i, rnd.choice([3, 8]))
            number = rnd.randint(0, 9)
            if name.startswith("message"):
                number = message_state(m, rnd)
                yield name, op, number, m, MESSAGES[name]
            elif name.startswith("radio"):
                number = radio_state(m, rnd)
                yield name, op, number, m, RADIO[name]
            elif "instruments" in name:
                random_instruments(m, rnd)
                yield name, op, number, m, run_key if "key" in name else run_instruments
            else:
                if name in ("flames", "objects attached"):
                    random_flames(m, rnd, ships, name != "flames")
                elif name == "timers":
                    random_old_flames(m, rnd)
                yield name, op, number, m, FUNCTIONS[name][2]


def mission_state(name, rnd):
    """A sector of the mission entered (the state of FROM, its random generators and the player's place drawn) -> registers,
    model before, what to run."""
    while True:
        m = f.Mem(start_state.state(), TABLES)
        m.sl(f.RANDOM, rnd.randint(0, f.M))
        m.sl(f.RANDOM3, rnd.randint(0, f.M))
        m.svec(f.POS, [c + (rnd.randint(-3000, 3000) << 8) for c in m.vec(f.POS)])
        m.sw(mission.EMS, rnd.randint(0, 1))
        sectors = [k for k in range(10) if m.w(mission.sector(k) + 0x2B)]
        k = rnd.choice(sectors)
        if name == "mission, enter":
            return [k] + [0] * 9, m, lambda m, _: mission.enter(m, k)
        try:
            mission.enter(m, k)
        except mission.NotModelled:
            continue
        break
    m.sounds.clear()
    m.music.clear()
    if name.startswith("areas"):
        return field_state(name, m, rnd)
    di = rnd.randint(0, 12)
    if name == "mission, next wave":
        if m.w(mission.WAVE) == -1 and rnd.random() < 0.7:
            m.sw(mission.WAVE, rnd.randint(1, 3))
        return [di] + [0] * 9, m, lambda m, _: mission.next_wave(m, di)
    if name == "mission, wave over":
        for i in range(1, 10):
            if m.w(f.SIDE + 2 * i) == 1 and m.w(f.TYPE + 2 * i) >= 12 and rnd.random() < 0.9:
                weapons.remove(m, i)
        m.sounds.clear()
        if rnd.random() < 0.5:
            m.sb(mission.EVENT, rnd.randint(0, 0x80))
            for a in (0x7D9B, 0x7D9F, 0x7DA1, 0x9180, 0x9182):
                m.sw(a, rnd.randint(0, 1))
        return [di] + [0] * 9, m, lambda m, _: mission.wave_over(m, di)
    if name == "mission, sector check":
        j = rnd.choice(sectors)
        r = mission.sector(j)
        m.svec(f.POS, [c + (rnd.randint(-m.w(r + 0x2B), m.w(r + 0x2B)) << 7) for c in m.vec(r + 0x1F)])
        return [0] * 10, m, lambda m, _: mission.check_sector(m)
    m.sb(mission.EVENT, rnd.choice([-1, rnd.randint(0, 0x80)]))
    m.sw(0x7D9F, rnd.randint(0, 1))
    m.sw(0x7DA3, rnd.randint(36, 39))
    m.sw(0x86E4, rnd.randint(0, 1))
    m.sw(loop.STEPS, rnd.randint(0, 200) * rnd.choice([1, 32]))
    return [0] * 10, m, lambda m, _: mission.pending(m)


def jump_state(name, rnd):
    """The state of FROM, ships and navigation points at random (test_jumps.state) -> registers, model before, what to run."""
    import test_jumps
    import jumps
    m = f.Mem(start_state.state(), TABLES)
    m.sl(f.RANDOM3, rnd.randint(0, f.M))
    test_jumps.state(m, rnd)
    if name == "jump, end of life":
        test_jumps.ends(m, rnd)
        return [0] * 10, m, lambda m, _: test_weapons.w.timers(m)
    if name == "jump, key J":
        test_jumps.key_state(m, rnd)
        return [0] * 10, m, lambda m, _: jumps.jump_key(m)
    if name == "jump, player":
        test_jumps.jump_state(m, rnd)
        return [0] * 10, m, lambda m, _: jumps.player_jump(m)
    if name == "autopilot, key A":
        import test_autopilot
        import autopilot
        m = f.Mem(start_state.state(), TABLES)
        m.sl(f.RANDOM, rnd.randint(0, f.M))
        m.sl(f.RANDOM3, rnd.randint(0, f.M))
        test_autopilot.state(m, rnd)
        m.sw(f.SHIFTS, rnd.choice([0, 0, 0, 0x200]))
        return [0] * 10, m, lambda m, _: autopilot.key(m, m.w(f.SHIFTS) & 0x600, POINTS["out"])
    if name == "player death":                              # (test_death.state : the player's death, 0x37fe0)
        import test_death
        import death
        m = f.Mem(start_state.state(), TABLES)
        m.sl(f.RANDOM, rnd.randint(0, f.M))
        m.sl(f.RANDOM3, rnd.randint(0, f.M))
        test_death.state(m, rnd)
        return [0] * 10, m, lambda m, _: death.death(m)
    i = rnd.randint(1, 9) if name == "jump out" else rnd.choice([0] + list(range(1, 10)) * 3)
    run = {"jump out": jumps.jump_out, "jump in": jumps.jump_in, "jump, arrive": jumps.arrive}[name]
    return [0] * 7 + [i, 0, 0], m, lambda m, _: run(m, i)


def vidcom_state(name, rnd):
    """The state of FROM, the VID-COM's at random (test_vidcom.state) -> registers, model before, what to run."""
    import test_vidcom
    m = f.Mem(start_state.state(), TABLES)
    m.sl(f.RANDOM, rnd.randint(0, f.M))
    m.sl(f.RANDOM3, rnd.randint(0, f.M))
    test_vidcom.state(m, rnd)
    m.d[0xC2DE:0xC35E] = bytes(0x80) if rnd.random() < 0.3 else m.d[0xC2DE:0xC35E]     # (COMMUNIC.YOU not loaded yet)
    v = vidcom
    if name == "vidcom, landing":
        i = rnd.randint(1, 9)
        m.sw(f.TYPE + 2 * i, rnd.choice([12, 13, 14]))
        m.sw(v.PILOT + 2 * i, m.w(v.HOME))
        m.sb(v.CLEARED, rnd.choice([0, 1, 1]))
        m.sw(f.STATE, rnd.choice([0, 0, 1]))
        if rnd.random() < 0.7:
            m.svec(f.SPEED, [0, 0, 0])
        m.svec(f.POS + 12 * i, [c + (rnd.randint(-600, 600) << 8) for c in m.vec(f.POS)])
        return [0] * 7 + [i, 0, 0], m, lambda m, _: v.landing(m, i)
    if name == "vidcom, key":
        k = rnd.choice([0x2E, 0x2E, 2, 3, 4, 5, 6, 10])
        return [0, k] + [0] * 8, m, lambda m, _: v.key(m, k, True)
    if name == "vidcom, choose":
        n = rnd.randint(0, max(0, m.w(v.COUNT) - 1))
        return [n] + [0] * 9, m, lambda m, _: v.choose(m, n)
    if name == "vidcom, send":
        j, msg = rnd.randint(1, 9), rnd.choice(list(range(1, 14)) + list(range(20, 32)))
        return [0, j, msg] + [0] * 7, m, lambda m, _: v.send(m, 0, j, msg)
    run = {"vidcom, recipient": v.menu_recipient, "vidcom, message": v.menu_message, "vidcom, refresh": v.refresh,
           "vidcom, open": v.open_menu, "vidcom, objectives": v.objectives}[name]
    return [0] * 10, m, lambda m, _: run(m)


def field_state(name, m, rnd):
    """In a sector entered : an area (one of the sector's, else made), the player near it ; "follow" : inside it, objects
    already there."""
    if m.w(fields.NFIELDS) == 0:
        m.sw(fields.NFIELDS, 1)
        a = fields.FIELDS
        m.sw(a, 5)
        m.svec(a + 2, [c + (rnd.randint(-4000, 4000) << 8) for c in m.vec(f.POS)])
        m.sw(a + 0xE, rnd.randint(2000, 8000))
        m.sw(a + 0x10, m.w(a + 0xE))
    a = fields.FIELDS + 20 * rnd.randrange(m.w(fields.NFIELDS))
    m.sw(a, rnd.choice([5, 6]))
    m.sw(0xBDA2, 0)
    m.sw(fields.DEMO, 0)
    m.svec(f.SPEED, [rnd.randint(-0x6000, 0x6000) for _ in range(3)])
    m.sw(loop.VIEW, rnd.choice([0, 0, 1, 2]))
    for g in (0x60D6, 0x6162):
        m.sw(g, rnd.choice([0, 0, rnd.randint(-20, 20)]))
    m.sw(fields.PSPEED, rnd.randint(-5, 40))
    if name == "areas, check":
        if rnd.random() < 0.5:
            r = (m.w(a + 0xE) + 0x10CC) << 8
            m.svec(f.POS, [c + rnd.randint(-r, r) for c in m.vec(a + 2)])
            fields.areas(m)
            m.sounds.clear()
        r = (m.w(a + 0xE) + 0x10CC) << 8
        m.svec(f.POS, [c + rnd.randint(-r, r) for c in m.vec(a + 2)])
        return [0] * 10, m, lambda m, _: fields.areas(m)
    m.svec(f.POS, [c + (rnd.randint(-m.w(a + 0xE), m.w(a + 0xE)) << 7) for c in m.vec(a + 2)])
    fields.areas(m)
    for _ in range(rnd.randint(0, 30)):
        m.sw(fields.IMAGES, m.w(fields.IMAGES) + 1)
        fields.step(m)
    for j in range(20):                                     # (as the projection would)
        i = m.b(fields.PLACES + j)
        if i != -1 and rnd.random() < 0.5:
            m.sw(loop.SCREEN_X + 2 * i, rnd.choice([rnd.randint(0, 319), loop.HIDDEN]))
            m.sw(loop.DEPTH + 2 * i, rnd.randint(0, 4000))
    m.sw(fields.IMAGES, rnd.randint(-100, 3000))
    m.sounds.clear()
    return [0] * 10, m, lambda m, _: fields.step(m)


def intel_slots(m, rnd):
    """The INTEL slot of each ship (6E46) : -1 to 4 in the game ; another value makes 0x3298c write outside its table of 5 words."""
    for i in range(10):
        if not -1 <= m.w(ai.STYLE + 2 * i) <= 4:
            m.sw(ai.STYLE + 2 * i, rnd.choice([-1, 0, 1, 2, 3, 4]))


def battle(m, name, rnd):
    """-> registers, model before, what to run."""
    real = name.split(",")[0] if "player" in name else name
    _, args, model = test_weapons.FUNCTIONS[real]
    test_weapons.battle(m, rnd)
    intel_slots(m, rnd)
    if m.b(weapons.TARGET) == -1:
        m.sw(0x74A, 0)                                      # (aiming at nothing : a vector read in front of the table)
    a = args(m, rnd)
    if real == "systems":
        if "player" in name:
            a[2] = 0
        elif a[2] == 0:                                     # (the player : the other one)
            a[2] = 1
    if name == "create" and (a[2] < 7 or 0xF <= a[2] <= 0x14):     # (ships, missiles : places 1 to 9 only)
        a[1], a[3] = max(a[1], 0), 1 + a[3] % 9
    regs = REGISTERS.get(real, (lambda a: [0] * 7 + a) if real in AI_NAMES else list)(a)
    return (regs + [0] * 10)[:10], m, lambda m, _: model(m, a)


def words(m, regs):
    """The state in 68000 order, the vectors of the arguments too."""
    d = bytearray(state68.convert(m.d))
    for k in range(test_weapons.A, test_weapons.A + 24, 4):
        d[k:k + 4] = m.d[k:k + 4][::-1]
    d[0xA54C:0xA70E] = b"".join(struct.pack(">6H", *([0xFFFF, 0, 0, 0, s[1], 0] if s[0] == "stop" else [x & 0xFFFF for x in s]))
                                for s in m.sounds[:36]).ljust(0x1C0, b"\0") + struct.pack(">H", min(36, len(m.sounds)))   # (SOUND_LOG)
    d[0xFF00:0xFF5A] = (m.line_text or b"")[:89].ljust(90, b"\0")    # (the line's text : loop_t.s, out)
    asked = [(n, mode) for n, mode, _ in m.music if n != -1][:16]
    d[0xA70E:0xA750] = struct.pack(">H", len(asked)) + b"".join(struct.pack(">2H", *x) for x in asked).ljust(0x40, b"\0")
    return bytes(d)


def script(steps, seed):
    """Keys held at each step : (shifts, codes)."""
    rnd = random.Random(seed)
    held, shift, out = {}, 0, []
    for _ in range(steps):
        held = {k: n - 1 for k, n in held.items() if n > 1}
        shift = max(0, shift - 1) or (20 if rnd.random() < 0.01 else 0)
        if rnd.random() < 0.15 and len(held) < 4:
            held[rnd.choice(list(KEYS.values()) + [0x31, 0x14, 0x14, 0x26, 0x39, 0x39, 0x39, 0x39, 0x1C, 0x1C, 0x22, 0x11]
                            + VC_KEYS + [0x3F, 0x40, 0x41, 0x42, 0x43])] = rnd.randint(1, 15)     # (F5-F9 : views.py)
        out.append((0x60 if shift else 0, sorted(held)))
    return out


VC_KEYS = [0x2E, 0x2E, 2, 3, 4] if os.environ.get("COMMS") else []     # (COMMS=1 : the VID-COM's keys in the flight too)


def battlefield(seed):
    """The start of the first flight, ships in front of the player, enemies among them, missiles for him."""
    m, rnd = f.Mem(start_state.state(), TABLES), random.Random(seed)
    if FIGHT:                                               # (the player and his wingman last ; the dice differ)
        m.sl(f.RANDOM, rnd.getrandbits(31))
        m.sl(f.RANDOM3, rnd.getrandbits(31))
        for i in (0, 1):
            for j in range(4):
                m.sw(weapons.ARMOUR + 8 * i + 2 * j, 3000)
        return m
    for i in (3, 4, 5):
        weapons.create(m, i, 0, -1)
        m.svec(f.FRONT + 12 * i, m.vec(f.FRONT + 12))
        m.svec(f.RIGHT + 12 * i, m.vec(f.RIGHT + 12))
        m.svec(f.TOP + 12 * i, m.vec(f.TOP + 12))
        m.sl(f.SETPOINT + 4 * i, 0x2000)
        m.sw(f.HELD + 2 * i, 4)
        m.sw(f.SPIN + 2 * i, -1)
        m.sw(f.STATE + 2 * i, -1)
    test_weapons.arrange(m, rnd, weak=seed % 5 < 2)
    return m


def fly(steps, seed):
    """The model's flight : the state after each step."""
    m = battlefield(seed)
    board = loop.Keyboard()
    for shifts, held in script(steps, seed):
        m.sounds.clear()
        m.music.clear()
        m.sw(f.SHIFTS, shifts)
        events = board.step(set(held))
        if m.w(0x7D52) == 0:                                # (a jump going on : no keys, 0x736d)
            loop.keys(m, events)
            for kind, k in events:
                if kind == 4:
                    instruments.keys(m, k, POINTS["skip"])
                    vidcom.key(m, k, True)
        loop.step(m)
        loop.image(m)
        radio.tick(m)
        lock.step(m)
        instruments.logic(m, POINTS["out"])
        yield m


def case(n, steps, seed):
    flames = state68.flames(loop.flames_of)
    assert len(flames) <= FLAMES_MAX, len(flames)
    out, count = [bytes(POINTS["skip"] + POINTS["out"]) + flames.ljust(FLAMES_MAX, b"\0")
                  + radio_block() + mission_block()], 0
    for _, op, number, m, _ in states(n, seed):
        regs = number if isinstance(number, list) else [number] + [0] * 9
        out.append(struct.pack(">12H", op, regs[0] & 0xFFFF, *[x & 0xFFFF for x in regs]) + words(m, regs))
        count += 1
    out.append(struct.pack(">12H", FLIGHT, steps, *[0] * 10) + words(battlefield(seed), []))
    for shifts, held in script(steps, seed):
        out.append(struct.pack(">8H", shifts, *(held + [0] * 7)[:7]))
    CASE.write_bytes(b"".join(out) + bytes(24))
    ARGS.parent.mkdir(parents=True, exist_ok=True)
    ARGS.write_text(f"{n} {steps} {seed}")
    print(f"{count} cases, a flight of {steps} steps -> {CASE.relative_to(ROOT)} ({CASE.stat().st_size} bytes)")


RADIO_MAX = 65536                                           # (room in loop_t.s)
MISSION_MAX = 32768                                         # (loop_t.s)


def mission_block():
    """The mission's files (make_fly.mission_data), then in its last 64 bytes SO2's views (loop.so2_views : loop_t.s so2_views)."""
    sys.path.insert(0, str(ROOT / "tools-py"))
    import make_fly
    data = make_fly.mission_data()
    assert len(data) <= MISSION_MAX - 64, len(data)
    return data.ljust(MISSION_MAX - 64, b"\0") + loop.so2_views().ljust(64, b"\0")


def radio_block():
    """The radio's data (make_fly.radio_data) : its offset (long), then the texts and the sizes of the blocks ; no speech, no
    faces (their sets : 0)."""
    sys.path.insert(0, str(ROOT / "tools-py"))
    import make_fly
    data, head = bytearray(16), []                          # (offsets below 16 : "not here")

    def piece(name, b):
        at = len(data)
        data.extend(b + b"\0" * (len(b) & 1))
        if name == "RADIO":
            head.append(at)
        return at
    m = f.Mem(start_state.state(), None)
    for i in range(10):                                     # (no pilot here : no speech's bytes)
        m.sb(0x6E8C + i, -2)
    for k in range(16):
        m.sb(0x7609 + 60 * k, -2)
    make_fly.radio_data(m, piece, lambda name, which: make_fly.FIXED_SETS.index("static") if which == 0x1C else 0, [])
    data[0:4] = struct.pack(">I", head[0])
    assert len(data) <= RADIO_MAX, len(data)
    return bytes(data).ljust(RADIO_MAX, b"\0")


def gaps(got, m):
    want = words(m, [])
    if got == want:
        return None
    bad = [k for k in range(0x10000) if got[k] != want[k]]
    return len(bad), [(f"{k & ~1:04x}", got[k & ~1:(k & ~1) + 2].hex(), want[k & ~1:(k & ~1) + 2].hex()) for k in bad[:int(os.environ.get("NGAP", 8))]][::2]


def compare():
    n, steps, seed = map(int, ARGS.read_text().split())
    data = OUTPUT.read_bytes() if OUTPUT.exists() else b""
    total = n * len(NAMES) + steps
    if len(data) != total * 0x10000:
        print(f"LOOPT.OUT : {len(data)} bytes, {total * 0x10000} expected")
        return 1
    k, stats, wrong = 0, {}, 0

    def note(name, m):
        nonlocal k, wrong
        g = gaps(data[k * 0x10000:(k + 1) * 0x10000], m)
        k += 1
        s = stats.setdefault(name, [0, 0, None])
        s[0] += 1
        if g:
            wrong += 1
            s[1] += 1
            s[2] = s[2] or (s[0], g)
    for name, _, number, m, model in states(n, seed):
        weapons.chain.depth, weapons.chain.ever, weapons.chain.unset = 0, False, False
        try:
            model(m, [number])
        except (NotImplementedError, mission.NotModelled):  # (left out : ejection of a wingman ; mission.py's)
            weapons.chain.ever = True
        if weapons.chain.unset or weapons.chain.ever:       # (a word that the original never wrote ; a chain without end)
            k += 1
            continue
        note(name, m)
    for m in fly(steps, seed):
        note("flight, the 68030 flying alone", m)
    for name, (c, w, ex) in stats.items():
        print(f"  {name:32s} {c:5d} cases, {w} gap(s)" + (f"\n     ex. (case, (bytes, [address, 68030, model])) {ex}" if ex else ""))
    return 1 if wrong else 0


if __name__ == "__main__":
    if sys.argv[1] == "case":
        case(*[int(sys.argv[2 + k]) if len(sys.argv) > 2 + k else v for k, v in enumerate((30, 200, 1))])
    else:
        sys.exit(compare())
