# Random state of an object for the tests of the flight model (test_flight.py : the original, test_flight68.py : the 68030).
import flight as f


def shake(m, i, rnd, ships):
    """Random state of object i (and of the player's side, difficulty, stick...)."""
    p = rnd.random
    k = 12 * i
    front, top = [rnd.randint(-256, 256) for _ in range(3)], [rnd.randint(-256, 256) for _ in range(3)]
    for a, v in zip((f.RIGHT, f.TOP, f.FRONT), f.reorthonormalise(m.t, None, top, front)):
        m.svec(a + k, v)
    m.svec(f.SPEED + k, [rnd.randint(-(v := rnd.choice([200, 40000, 150000])), v) for _ in range(3)])
    m.svec(f.POS + k, [rnd.randint(-2**30, 2**30) for _ in range(3)])
    m.sb(f.CLASS + i, rnd.choice(ships))
    two = lambda a, v: m.sw(a + 2 * i, v)
    two(f.TYPE, rnd.choice([0, 3, 10, 11, 11, 12, 12, 12, 13]))
    two(f.STATE, rnd.choice([-1, -1, -1, 0, 1, 1, 2, 3, 3, 4, 5, 6, 6, 7, 8, 8, 9]))
    two(f.TIMER, rnd.choice([0, 1, 2, 3, 8]))
    two(f.SIDE, rnd.randint(0, 2))
    two(f.FLAGS, rnd.choice([0, 0, 0, 1, 2, 3]))
    two(f.VMAX, rnd.randint(5, 600))
    two(f.SPIN, rnd.choice([-1, -1, 0, 3]))
    two(f.HELD, rnd.choice([0, 0, 0, 0, 1]))
    two(f.SKILL, rnd.choice([-4, -1, 0, 1, 3, 4, 5, 5, 6, 12]))
    two(f.W641E, rnd.choice([0, 0, 0, 0x33]))
    for a in (f.PITCH, f.YAW, f.ROLL):
        two(a, rnd.choice([0, 0, rnd.randint(-15, 15), rnd.randint(-359, 359)]))
    for a in (f.AIM_PITCH, f.AIM_YAW, f.AIM_ROLL):
        two(a, rnd.choice([0, rnd.randint(-15, 15), rnd.randint(-359, 359)]))
    m.sb(f.DRAW + i, 7)
    m.sl(f.FUEL + 4 * i, rnd.choice([rnd.randint(-300, 300), rnd.randint(0, 2**24)]))
    m.sl(f.SETPOINT + 4 * i, rnd.choice([0, rnd.randint(0, 600 * 256), rnd.randint(0, 3000)]))
    m.sw(f.SIDE, rnd.randint(0, 2))
    m.sw(0xAE00, rnd.randint(0, 3))
    m.sw(0xADA0, rnd.randint(0, 3))
    m.sw(0xC52C, rnd.choice([0, 1, 5, 7, rnd.randint(0, 1000)]))
    for a in (f.STICK_P, f.STICK_Y, f.STICK_R):
        m.sw(a, rnd.randint(-9, 9))
    m.sb(f.KEY, rnd.choice([0x47, 0x48, 0x49, 0x4B, 0x4D, 0x4F, 0x50, 0x51, 0x33, 0x34, 0x52, 0x53, rnd.randint(0, 255)]))
    m.sb(f.PREVIOUS, rnd.randint(0, 255))
    m.sw(f.SHIFTS, rnd.choice([0, 0, 0x40, 0x80, 0xFF3F]))
    m.sw(f.DAMAGE, rnd.randint(0, 4))
    m.sl(f.RANDOM, rnd.randint(1, f.M))
    m.sl(f.RANDOM3, rnd.randint(1, f.M))
    m.sw(0x43C3, rnd.randint(0, 8))                     # (step counter : the failure's sound 1 step in 3)
    m.sl(0xC41A, 0)                                     # (no afterburner sound under way)
