#!/usr/bin/env python3
# Model of the player's death in WC2.EXE (0x37fe0, called by the gameflow 0x3c0de when the flight ends with B0 = 4) : the flight's
# memory given back, the view 10 (behind the player, no cockpit), 8 pictures of the pilot burning (PILOTANM.VGA over block 3 of the
# cockpit's file ; the 8th on white) with 7 steps of the paused flight between them ; then B0 = 0 and the flight read again, the
# view 5 (the camera chasing the player), 60 steps and images in which the player's ship ends (0x2e2e7 at the third) ; B0 = 4 again,
# the palette faded out. The pictures, sounds and files are asked of the display (asked) ; a key ends both loops (not modelled :
# the player's death is not interrupted here). Checked by test_death.py ; reference of src/death.i.
import flight as f
import loop
import sounds
import weapons as w
from flight import s32, m16, fmul, fdiv, POS, SPEED, TOP, FRONT, RIGHT, TYPE, W641E
from loop import CAM, VIEW

asked = []
B0, B2 = 0xB0, 0xB2
VIEW_T = 0x43C7                     # (byte : the object the views from outside look at)
SLOW, VMAX_LO = 0x938B, 0x938D      # (view 5 : slow camera ; its longest move, a long)
AIMS, EFFORTS = 0x43C8, 0x43CE      # (the camera's angles left and its servo's maxima : pitch, yaw, roll)
PILOT_IMAGES = 8
CHASE_IMAGES = 60


def roll_left(m, i, t):
    """0xeb63 : the roll between object i's top and object t's (degrees, -180..180)."""
    x = f.dot(m.vec(TOP + 12 * i), m.vec(RIGHT + 12 * t))
    y = f.dot(m.vec(TOP + 12 * i), m.vec(TOP + 12 * t))
    x, y, _ = f.normalise(m.t, [x, y, 0])
    a = loop.acos(m, y)
    if x >= 0:
        a = m16(360 - a)
    return w.half_turn(a)


def servo_camera(m):
    """0x47990 : the camera's rotation speeds brought towards its angles left (0x2c439 on each axis)."""
    speeds = (f.PITCH + 2 * CAM, f.YAW + 2 * CAM, f.ROLL + 2 * CAM)
    effort = 0
    for k, s in enumerate(speeds):
        effort = m16(effort + m16(abs(m16(m.w(s) - m.w(AIMS + 2 * k)))))
    for k, s in enumerate(speeds):
        v, a = f.servo(m.w(s), m.w(AIMS + 2 * k), effort, m.w(EFFORTS + 2 * k))
        m.sw(s, v)
        m.sw(AIMS + 2 * k, a)


def set_length(m, v, n):
    """0xef08 : v normalised, times n (24.8)."""
    return loop.times(f.normalise(m.t, v), n)


def chase(m):
    """0x47a32, the camera of view 5 : towards a point 700 (500 slow) short of the object looked at, by a twenty-fifth (a seventh)
    of the way each step, at most [938D] ; its front at it, its roll brought to the object's."""
    t = m.b(VIEW_T)
    t = t - 256 if t & 0x80 else t
    if m.w(TYPE + 2 * t) == 0:
        return
    k = 12 * CAM
    p = m.vec(POS + 12 * t)
    to = loop.sub(p, m.vec(POS + k))
    near = set_length(m, to, s32(m16(0xFE0C if m.w(SLOW) else 0xFD44) << 8))
    v = loop.sub(loop.add(near, p), m.vec(POS + k))
    d = s32(m16(7 if m.w(SLOW) else 0x19) << 8)
    v = [fdiv(c, d) for c in v]
    most = s32(m.l(VMAX_LO))
    if s32(m.t.length(v)) > most:
        v = set_length(m, v, most)
    m.svec(SPEED + k, v)
    m.svec(FRONT + k, w.fit(to))
    for a, u in zip((RIGHT, TOP, FRONT), f.reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, u)
    r = roll_left(m, CAM, t)
    m.sw(AIMS + 4, r)
    if r != 0:
        if abs(r) <= 4:
            m.sw(AIMS + 4, 0)
            m.svec(TOP + k, m.vec(TOP))
        else:
            m.sw(EFFORTS + 4, 4)
            servo_camera(m)
            f.rotations(m, CAM)
    m.svec(POS + k, loop.add(m.vec(POS + k), m.vec(SPEED + k)))


def chase_start(m):
    """0x48770 (0x48451(5), its own part) : the camera 1200 behind the object looked at, its top, still."""
    t = m.b(VIEW_T)
    t = t - 256 if t & 0x80 else t
    k = 12 * CAM
    v = loop.times(m.vec(FRONT + 12 * t), s32(0xFFFB5000))
    m.svec(POS + k, loop.add(m.vec(POS + 12 * t), v))
    m.svec(TOP + k, m.vec(TOP + 12 * t))
    m.svec(FRONT + k, v)
    for a, u in zip((RIGHT, TOP, FRONT), f.reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, u)
    m.svec(SPEED + k, [0, 0, 0])


def view(m, n):
    """0x48451(n, 0) : nothing in the first 8 images of a flight (0x8ded)."""
    if m16(m.w(0x8F1)) >= 8:
        loop.change_view(m, n)


def images(m, n, kill=None):
    """n times 0x71d0 (a step 0x5b68 ; with B0 = 0 an image 0x7031) ; 0x2e2e7(0) after the step `kill`."""
    for k in range(n):
        loop.step(m)
        if m.w(B0) == 0:
            if m.w(B2) <= 1:
                asked.append(("fill",))
            m.sw(B2, m16(m.w(B2) - 1))
            if m16(m.w(B2)) <= 0:
                loop.image(m)
        if k == kill:
            w.explode(m, 0)


def death(m):
    """0x37fe0."""
    import mission
    m.sw(0xAE, 1)
    m.sw(0x86E4, 0)
    m.sw(0x86E6, 1)
    if m.w(loop.NAV) != -1:                                 # (0xbb1f)
        w.remove(m, m.w(loop.NAV))
    asked.append(("files out",))                            # (0x3a916)
    mission.free_big_images(m)                              # (0x31c81)
    for n in range(4):
        if m.w(0x45BB + 22 * n) != -1:
            mission.free_class(m, n)
    for i in range(70):
        if m.w(W641E + 2 * i) == 0x2C:
            w.remove(m, i)
    m.sw(0xADAE, 1)
    asked.append(("music out",))                            # (0x8093 ; 0x7e0c : the piece made ready)
    sounds.piece(m, 0x20, 2, 1)                             # (0x806d)
    f.play(m, 0x560, pan=0x40, ident=0x1E, prio=10, volume=0x7F)   # (0x8548 : DS:0560)
    view(m, 10)
    m.sw(B2, 1)
    for k in range(PILOT_IMAGES):
        if k != 7:
            images(m, 1)
        asked.append(("pilot", k))
    asked.append(("files in",))                             # (0x5a47, 0x3ab66, 0x3a24d, 0x31cac)
    m.sw(B0, 0)
    m.sw(0xADAE, 0)
    view(m, 5)
    m.sw(B2, 1)
    images(m, CHASE_IMAGES, kill=2)
    m.sw(B0, 4)
    mission.free_big_images(m)
    for n in range(4):
        if m.w(0x45BB + 22 * n) != -1:
            mission.free_class(m, n)
    m.sw(0xB3CC, 0)
    m.sw(0xB3D0, 0xC7)
    asked.append(("fade",))
    m.sw(0x86E4, 1)
    m.sw(0x86E6, 0)
