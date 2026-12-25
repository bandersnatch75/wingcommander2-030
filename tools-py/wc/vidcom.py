"""The VID-COM (C : the player's messages to the other ships, screen 1 in mode 4) and the landing of WC2.EXE.

Menu : overlay 0x2a4a0 (0x2a4f0 .. 0x2abef) ; the messages : overlay 0x2b040 (0x2b363) ; the landing : the end of 0x48e4b for a
ship (0x493c4). Matched against WC1's (wingcommander-falcon radio.py : 0x25a18 ...), then checked against WC2.EXE by
test_vidcom.py. Reference of src/vidcom.i.

Menu state : 7B75 (0 none, 1 the recipient, 2 the message), 7B80 the recipient, 7B70 the options, 7B72 (0 : to be drawn
again), texts of the options C3A6 (words : the offsets of far pointers) and their values C2D7 (bytes), 7 each ; the messages'
texts (COMMUNIC.YOU, block k) : far pointers C2DE + 4 k, loaded the first time (here a fake : FAKE + k, compared as "zero or
not") ; title C298 (built in C29A) ; 7B76 radio silence ; 7B6E the taunts (block 14h, or C53C for an ace, | 1 once said).
Landing : B1D4 the pilot of the home (the carrier), BE landing possible in this mission, 9384 cleared, B0 = 1 : the flight
over (4698 : the ship landed on).
"""
import ai
import flight as f
import radio
import weapons as w

STATE, RECIPIENT, COUNT, VALID, SILENCE, TAUNT = 0x7B75, 0x7B80, 0x7B70, 0x7B72, 0x7B76, 0x7B6E
TEXTS, VALUES, MESSAGES, TITLE, TITLE_BUF = 0xC3A6, 0xC2D7, 0xC2DE, 0xC298, 0xC29A
FAKE = 0x4000                                           # (offsets of the texts once loaded : FAKE + k)
TARGET, WINGMAN, SIDE, TYPE, NAME = 0x6FF4, 0x468B, 0x672A, 0x64AA, 0x6EA0
KNOWN, ORDER, MODE, KIND, PILOT, HOME, CLEARED = 0x70E4, 0x6EC8, 0x6FE0, 0x641E, 0x6E1E, 0xB1D4, 0x9384
EVENT, EVENT_ASKED = 0x7D9A, 0x7D9D
END, LANDED_ON = 0xB0, 0x4698
SLOT_COMMS = 4


def menu(m):
    """The menu's state, for the tests."""
    return [m.b(STATE), m.b(RECIPIENT), m.w(COUNT), m.w(VALID)]


# --- the menu (0x2a4f0 ...) ---------------------------------------------------------------------------------
def clear(m, valid):
    """0x2a4f0."""
    if valid == 0:
        for k in range(7):
            m.sw(TEXTS + 2 * k, 0)
            m.sb(VALUES + k, -1)
    m.sw(COUNT, 0)
    m.sw(VALID, valid)


def empty(m):
    """0x2a523."""
    return m.w(COUNT) == 0


def add(m, text, value):
    """0x2a536 : an option (another than the one there : drawn again)."""
    n = m.w(COUNT)
    if m.w(VALID) == 1 and (m.w(TEXTS + 2 * n) != text or m.b(VALUES + n) != value):
        m.sw(VALID, 0)
    m.sw(TEXTS + 2 * n, text)
    m.sb(VALUES + n, value)
    m.sw(COUNT, n + 1)


def load(m, k):
    """0x10:0x3a5 : the text k of COMMUNIC.YOU into the heap ; here a fake far pointer (the tests : the original's)."""
    return FAKE + k, radio.DSEG


def add_message(m, k):
    """0x2a581 : message k of COMMUNIC.YOU (loaded the first time)."""
    a = MESSAGES + 4 * k
    if m.w(a) == 0 and m.w(a + 2) == 0:
        off, seg = load(m, k)
        m.sw(a, off)
        m.sw(a + 2, seg)
    add(m, m.w(a), k)


def title(m, text, prompt):
    """0x2a5c4 : the prompt at the bottom of screen 1 (0x9304 : unless it is there already), the title."""
    if m.w(0xB21A) != prompt or m.w(0xB21C) != radio.DSEG:
        radio.say_centre(m, prompt, m.b(0x8A85) & 0xFF, -1)
    m.sw(TITLE, text)


def strcpy(m, a, src):
    """0x4367."""
    n = m.d.index(b"\0", src) - src
    m.d[a:a + n + 1] = m.d[src:src + n + 1]


def strcat(m, a, src):
    """0x42c9."""
    strcpy(m, m.d.index(b"\0", a), src)


def is_open(m):
    """0x2a5e5."""
    return radio.slot(m, 1) == SLOT_COMMS


def opened(m):
    """0x2a5fe."""
    radio.push_slot(m, 1, SLOT_COMMS)
    m.sb(STATE, 1)


def close(m):
    """0x2a613."""
    if is_open(m):
        radio.pop_slot(m, 1)


def no_wingman(m):
    """0x2a62d."""
    return m.w(WINGMAN) == -1


def no_target(m):
    """0x2a640 : 0x40736."""
    return ai.gone(m, m.b(TARGET))


def someone(m):
    """0x2a655."""
    return not no_target(m) or not no_wingman(m)


def to(m, j):
    """0x2a671."""
    m.sb(RECIPIENT, j)
    m.sb(STATE, 2)


def menu_recipient(m):
    """0x2a681 : the wingman (his callsign, 1), the target : an enemy fighter (2 : "ENEMY TARGET" or "UNKNOWN"), a friend (3 :
    its callsign, or "UNKNOWN" : a fighter with an enemy near, the home, a big ship when an event waits) ; "Never mind" (0).
    No wingman : the target ; no target (or the wingman) : the wingman."""
    clear(m, m.w(VALID))
    title(m, 0x7BA6, 0x7BC9)
    t = m.b(TARGET)
    if no_wingman(m):
        to(m, t)
        return
    if no_target(m) or t == m.w(WINGMAN):
        to(m, m.w(WINGMAN))
        return
    add(m, m.w(NAME + 2 * m.w(WINGMAN)), 1)
    i = t
    if i != -1:
        k = 2 * i
        if m.w(SIDE + k) == 1 and m.w(TYPE + k) >= 12:
            add(m, 0x7BD0 if m.w(KNOWN + k) else 0x7BDD, 2)
        elif m.w(SIDE + k) == 0:
            if m.w(TYPE + k) >= 12 and m.w(ORDER + k) == 10:
                add(m, m.w(NAME + 2 * t), 3)
            if (m.w(TYPE + k) == 12 and ai.any_foe(m, 0, 0x36B0)) or m.w(PILOT + k) == m.w(HOME):
                add(m, m.w(NAME + 2 * t) if m.w(KNOWN + k) else 0x7BEA, 3)
            elif m.b(EVENT) != -1 and m.w(EVENT_ASKED) and m.w(KIND + k) >= 0x39:
                add(m, m.w(NAME + 2 * t), 3)
    add_message(m, 0)


def menu_message(m):
    """0x2a7c5 : the messages possible to the recipient, then the title "To: <callsign>"."""
    j = m.b(RECIPIENT)
    k = 2 * j
    ace = m.w(0xC552) != -1 and m.b(0x6E8C + j) == m.w(0xC552) and m.w(SIDE + k) == 1
    m.sw(TAUNT, (m.w(0xC53C) if ace else 0x14) | (m.w(TAUNT) & 1))
    clear(m, m.w(VALID))
    if m.w(KNOWN + k) == 0:
        add_message(m, 10)
    else:
        if j == m.w(WINGMAN) or (m.w(TYPE + k) == 12 and m.w(SIDE + k) == 0):
            if m.w(MODE + k) == 10 and ai.any_foe(m, 0, 0x36B0):
                add_message(m, 4)
            if not no_target(m) and m.w(SIDE + 2 * m.b(TARGET)) == 1:
                add_message(m, 1)
            for i in range(1, 10):
                if m.w(TYPE + 2 * i) == 12 and m.b(TARGET + i) == 0:
                    ai.look(m, 0, i)                        # (0xeaaf : 4404, 4406, 4408)
                    if m.w(0x4404) < -0x46 and m.w(0x4406) > 0x5A and m.w(0x4408) < 0xFA0:
                        add_message(m, 2)
                        break
            if j == m.w(WINGMAN):
                if m.w(0x717C) != -1:
                    add_message(m, 5)
                elif m.w(MODE + 2 * m.w(WINGMAN)) != 10:
                    add_message(m, 6)
            add_message(m, 8 if m.b(SILENCE) else 7)
            add_message(m, 3)
        if m.w(EVENT_ASKED) and m.b(EVENT) != -1:
            if m.w(SIDE + k) == 0 and m.w(KIND + k) >= 0x39:
                add_message(m, 9)
        elif m.w(SIDE + k) == 0:
            if m.w(PILOT + k) in (m.w(HOME), m.w(0xC1B0)) and m.b(CLEARED) == 0:
                add_message(m, 11 if m.w(0x14D6 + 0xF3 * m.b(0x4B3C + j)) < 0x1F4 else 9)
            if m.w(ORDER + k) == 10 and m.b(CLEARED) == 0:
                add_message(m, 12)
        if m.w(SIDE + k) == 1:
            for d in range(3):
                add_message(m, m.w(TAUNT) + d)
    if empty(m):
        close(m)
    elif m.w(COUNT) < 5:
        add_message(m, 0)
    if not is_open(m):
        return
    strcpy(m, TITLE_BUF, 0x7BF7 if m.w(COUNT) >= 5 else 0x7C0B)
    strcat(m, TITLE_BUF, m.w(NAME + k) if m.w(KNOWN + k) else 0x7C20)
    strcat(m, TITLE_BUF, 0x7C2D)
    title(m, TITLE_BUF, 0x7C2F)


def refresh(m):
    """0x2aa88 (each image in mode 4 : 0xd735) : the menu by its state ; changed : drawn again (0x9a31)."""
    if not is_open(m):
        return
    if m.b(STATE) == 1:
        menu_recipient(m)
    if m.b(STATE) == 2:
        menu_message(m)
    if m.w(VALID) == 0:
        m.sw(radio.SLOT_SHOWN + 2, 0)                   # (0x9a31 : screen 1 drawn again at the next image)


def open_menu(m):
    """0x2aaba : no talk on (0x9a4c), someone to talk to : mode 4 pushed, state 1."""
    if is_open(m):
        close(m)
    if not radio.talking(m) and not is_open(m) and someone(m):
        opened(m)
        clear(m, 0)
        refresh(m)


def draw(m):
    """0x2aaf3 (mode 4 new : 0xd713) : opened if not ; the screen cleared (0x99a0), the title, the options "\\n%d %s"."""
    if not is_open(m):
        open_menu(m)
    if is_open(m):
        m.sw(radio.SLOT_SHOWN + 2, radio.slot(m, 1))    # (0x99a0 : the screen black ; the texts : instruments.draw_comms)
        m.sw(VALID, 1)


def choose(m, n):
    """0x2ab66 : option n (key 1 + n) : the sound 608h ; state 1 : 0 closes, 1 the wingman, else the target ; state 2 : closed,
    the message sent (0x2b363) ; a taunt : 7B6E & FEh."""
    f.play(m, 0x608, 0)
    s = m.b(STATE)
    v = m.b(VALUES + n)
    if s == 0 or (s == 1 and v == 0):
        close(m)
    elif s == 1:
        to(m, m.w(WINGMAN) if v == 1 else m.b(TARGET))
        refresh(m)
    elif s == 2:
        close(m)
        send(m, 0, m.b(RECIPIENT), v)
        if v >= m.w(TAUNT):
            m.sw(TAUNT, m.w(TAUNT) & 0xFE)


def key(m, k, new):
    """0x6658, a key just pressed (new) : C (2Eh) : a talk on : its end (0x2ac6a) ; screen 1 not in mode 4 : mode 4 (0xd694 ->
    0x2aaf3) ; else closed. 1 to 9 (2 .. 10) : screen 1 in mode 4, option k - 2 (up to the one after the last : as the original).
    J (24h) : the jump (jumps.jump_key). A (1Eh) : the autopilot (autopilot.key)."""
    if not new:
        return
    if k == 0x2E:
        if radio.talking(m):
            radio.talk_end(m)
        elif radio.slot(m, 1) != SLOT_COMMS:
            screen_mode(m, 1, SLOT_COMMS)
        else:
            close(m)
    elif 2 <= k <= 10 and radio.slot(m, 1) == SLOT_COMMS and m.w(0x9389) == 0 and k <= m.w(COUNT) + 2:
        choose(m, k - 2)
    elif k == 0x24:                                     # J : the jump (0x3071f ; Alt+J, 0x389fa : left out)
        import jumps
        jumps.jump_key(m)
    elif k == 0x1E:                                     # A : the autopilot (0x66e9)
        import autopilot
        import loop
        autopilot.key(m, m.w(f.SHIFTS) & 0x600, loop.OUT if loop.OUT is not None else [0] * 8)


def screen_fails(m, s):
    """0x9bce : screen s fails : a sound, the screen emptied."""
    if m.w(0x9389) == 0 and m.w((0xB45E, 0xB472)[s]) > 0:
        radio.switch(m, s, 1, m.b(0x8A87) & 0xFF, 0x17, 0)
        if radio.slot(m, s) != 0:                       # (0x98c9 : one mode, 0)
            radio.blank(m, s)
        m.sb(radio.SLOT_N + s, 0)
        m.sw(radio.SLOT + 8 * s, 0)


def screen_mode(m, s, mode):
    """0xd694 for mode 4 (the screen in another mode) : the screen (damage 3) or the VID-COM (damage 4) fails : a sound, the screen
    emptied (0x9bce) ; else the sound 608h, the screen's modes taken off (0xd663 : a face, its talk ended), drawn again (0x9a31),
    the menu (0x2aaf3)."""
    if m.w(0x9389):
        return
    if f.damaged(m, 3) or (mode == SLOT_COMMS and f.damaged(m, 4)):
        screen_fails(m, s)
        return
    f.play(m, 0x608, m.w(0x88E + 2 * s))
    while m.b(radio.SLOT_N + s) > 0:
        if radio.slot(m, s) == radio.FACE_MODE:
            radio.talk_end(m)
        else:
            radio.pop_slot(m, s)
    m.sw(radio.SLOT_SHOWN + 2 * s, 0)                   # (0x9a31)
    if mode == SLOT_COMMS:
        draw(m)
    else:                                               # (0x98c9 : one mode ; key A : the navigation, 5)
        if radio.slot(m, s) != mode:
            radio.blank(m, s)
        m.sb(radio.SLOT_N + s, 0)
        m.sw(radio.SLOT + 8 * s, mode)
    import instruments
    instruments.screens(m)                              # (0xd428)


# --- the messages (0x2b363) ---------------------------------------------------------------------------------
def objectives(m):
    """0x2b040 : the navigation points not yet done : kinds 0, 1 done when visited ; 2 by the pilot of the point (+2) : orders 7, 9
    (escort) : 7605 = 1 when its ship is within the radius of the sector of C1AE (+2B) of the ship of C1B0, done then if seen ;
    6 : 7605 = 2 ; others 7605 = 0 and seen ; points of victory (8 : 25) ; kind 4 : 7605 = 3."""
    home = ai.ship_of(m, m.w(0xC1B0))
    lim = m.w(0x7207 + 0x65 * m.w(0xC1AE))
    n = 0
    while n < 8 and m.w(0x44F0 + 26 * n) != -1:
        kind = m.w(0x44F0 + 26 * n)
        if not point(m, n, 2):
            p = m.b(0x44F2 + 26 * n)
            r = 0x75CE + 60 * p
            if kind in (0, 1):
                if point(m, n, 1):
                    m.sb(0x44F4 + 26 * n, m.b(0x44F4 + 26 * n) | 2)
            elif kind == 2:
                o = m.w(r + 0x1B)
                if o in (7, 9):
                    s = ai.ship_of(m, p)
                    if s != -1 and home != -1 and ai.gap(m, s, home) < lim:
                        m.sb(r + 0x37, 1)
                    done = m.b(r + 0x37) == 1 and point(m, n, 4)
                elif o == 6:
                    done = m.b(r + 0x37) == 2
                else:
                    done = m.b(r + 0x37) == 0 and point(m, n, 4)
                if done:
                    m.sb(0x44F4 + 26 * n, m.b(0x44F4 + 26 * n) | 2)
                    m.sw(0x4683, m.w(0x4683) + 25)
            elif kind == 4:
                if m.b(r + 0x37) == 3:
                    m.sb(0x44F4 + 26 * n, m.b(0x44F4 + 26 * n) | 2)
        n += 1


def point(m, n, bit):
    """0xa1d6 (4 : seen), 0xa1f9 (1 : visited), 0xa21c (2 : done ; or no point)."""
    if bit == 2 and m.w(0x44F0 + 26 * n) == -1:
        return True
    return m.b(0x44F4 + 26 * n) & bit == bit


def granted(m):
    """0x2b271 : landing granted ? No with an enemy ship ; yes with a kill (CC88), or a point (but kind 1) done, or visited (kind
    other than 2)."""
    if any(m.w(TYPE + 2 * i) >= 12 and m.w(SIDE + 2 * i) == 1 for i in range(10)):
        return False
    ok = m.b(0xCC88) > 0
    for n in range(m.b(0x44E1)):
        kind = m.w(0x44F0 + 26 * n)
        if kind == 1:
            continue
        if point(m, n, 2) or (point(m, n, 1) and kind != 2):
            ok = True
    return ok


def busy(m, j):
    """0x2b1a6 : order 5."""
    return m.w(ORDER + 2 * j) == 5


def reply(m, j, yes):
    """0x2b1be : "yes" (0) or "no" (1) : 0xcb81."""
    w.radio(m, j, 0 if yes else 1)


def wingman_free(m, j):
    """0x2b1dc : the wingman's task (7180) : 1 no enemy (0x407f4(0)) ; 2 none on his tail (0x40a2c) ; 3 yes ; 4 none within 5000."""
    if j != m.w(WINGMAN):
        return False
    t = m.w(0x7180)
    if t == 1:
        return enemy(m)
    if t == 2:
        return ai.on_my_tail(m, 0) != -1
    if t == 3:
        return True
    if t == 4:
        return ai.any_foe(m, j, 0x1388)
    return False


def enemy(m):
    """0x407f4(0) : an enemy ship (not dying) ?"""
    return any(ai.alive(m, i) and m.w(SIDE + 2 * i) == 1 for i in range(10))


def wont_attack(m, j, t):
    """0x2b23b."""
    return t == j or m.w(SIDE + 2 * t) == m.w(SIDE + 2 * j) or busy(m, j)


def mode_keep(m, i, n):
    """0x40cb7 : 0x40c91, the manoeuvre's target kept."""
    ai.steady(m, i)
    ai.step_keep(m, i, -1)
    m.sw(MODE + 2 * i, n)


def can_rtb(m, j, order):
    """0x2b2f2 (order : 6E6E) : the wingman's task (717E) : 1 no ; 2 no enemy within 10 000 ; 3 none within 5 000 of him ; 4
    0x41778(0) ; 5 his order 10."""
    if order <= 4 or j != m.w(WINGMAN):
        return True
    t = m.w(0x717E)
    if t == 1:
        return False
    if t == 2:
        return not ai.any_foe(m, 0, 0x2710)
    if t == 3:
        return not ai.any_foe(m, j, 0x1388)
    if t == 4:
        import sounds
        return sounds.done(m, 0)
    if t == 5:
        return m.w(ORDER + 2 * j) == 10
    return True


def send(m, sender, j, msg):
    """0x2b363 : message msg from sender to j : 1 attack my target, 2 help me, 3 return to base, 4 break and attack, 5 keep
    formation, 6 form on my wing, 7 / 8 radio silence, 9 request landing (an event that waits : its script), 10 identify
    yourself, 11 request docking, 12 refuelling, 13, 20-31 taunts."""
    t = m.b(TARGET + sender)
    k = 2 * j
    if msg == 3:
        if can_rtb(m, j, m.w(0x6E6E + k)) and ai.flee(m, j, -1):
            m.sw(0x717A, 0)
            reply(m, j, 1)
        else:
            reply(m, j, 0)
    elif msg == 1:
        m.sw(0x717A, 1)
        m.sw(0x717C, -1)
        if wont_attack(m, j, t) or (ai.has(m, j, 0x13) == -1 and not w.passes(m, t, j)):
            reply(m, j, 0)
        else:
            ai.attack_mode(m, j, t, 8)
            reply(m, j, 1)
    elif msg == 2:
        m.sw(0x717A, 1)
        m.sw(0x717C, -1)
        e = -1
        for d in range(10):
            if m.w(TYPE + 2 * d) >= 12 and m.w(0x6752 + 2 * d) != 9 and m.w(SIDE + 2 * d) != m.w(SIDE + k) \
                    and m.b(TARGET + d) == sender:
                e = d
                break
        if e == -1:
            send(m, sender, j, 6)
            return
        ai.attack_mode(m, j, e, 8)
        reply(m, j, 1)
    elif msg == 4:
        m.sw(0x717A, 1)
        m.sw(0x717C, -1)
        if m.w(MODE + k) == 10:
            ai.mode(m, j, 11)
            reply(m, j, 1)
        else:
            reply(m, j, 0)
    elif msg == 6:
        m.sw(0x717A, 0)
        if wingman_free(m, j):
            ai.mode(m, j, 10)
            m.sw(0x717C, -0x96)
            reply(m, j, 1)
        else:
            reply(m, j, 0)
    elif msg == 5:
        m.sw(0x717A, 0)
        if not wingman_free(m, j):
            mode_keep(m, j, 11)
            reply(m, j, 0)
        else:
            m.sw(0x717C, -0x96)
            reply(m, j, 1)
    elif msg in (7, 8):
        m.sb(SILENCE, 0)
        reply(m, j, 1)
        m.sb(SILENCE, 1 if msg == 7 else 0)
    elif msg == 11:
        objectives(m)
        if granted(m):
            m.sb(CLEARED, 1)
            w.radio(m, j, 0x12)
        else:
            w.radio(m, j, 0x13)
    elif msg == 12:
        objectives(m)
        if granted(m):
            m.sb(CLEARED, 1)
            w.radio(m, j, 0x14)
            m.sw(0x7C5A, 1)
        else:
            w.radio(m, j, 0x15)
    elif msg == 9:
        if m.b(EVENT) != -1 and m.w(EVENT_ASKED):
            ai.asked.append(("scene", m.b(EVENT) & 0xFF))  # (0x52fc3 : the scene engine, not modelled)
            m.sb(EVENT, -1)
            m.sw(EVENT_ASKED, 0)
        elif m.w(PILOT + k) == m.w(HOME):
            objectives(m)
            if granted(m):
                m.sb(CLEARED, 1)
                w.radio(m, j, 0x10)
            else:
                w.radio(m, j, 0x11)
        else:
            w.radio(m, j, 0x11)
    elif msg in range(20, 32):
        if w.rand100(m) < 0x46 or (m.w(0x6E6E + k) == 5 and m.w(SIDE + k) == 1):
            w.radio(m, j, msg + 0x19 - m.w(TAUNT))
            m.sw(TAUNT, m.w(TAUNT) | 1)
        if m.b(TARGET + j) != sender and not busy(m, j):
            ai.attack_mode(m, j, sender, 8)
    elif msg == 10:
        if m.w(SIDE + 2 * t) != 1:
            w.radio(m, j, 0xF)
            m.sw(KNOWN + k, 1)
    elif msg == 13:
        if m.w(WINGMAN) != -1:
            w.radio(m, j, 0xF)
            m.sw(0x4696, 1)


# --- the landing (0x493c4) ----------------------------------------------------------------------------------
def landing(m, i):
    """The end of a ship's life (0x48e4b) : the home, landing possible (BE), cleared (9384), the player not in state 1 nor faster
    than his maximum (0x4046b), within 700 : the flight over (B0 = 1)."""
    if m.w(PILOT + 2 * i) != m.w(HOME) or m.w(0xBE) == 0 or m.b(CLEARED) == 0:
        return
    if m.w(0x6752) == 1 or ai.speed(m, 0) > m.w(0x7030):
        return
    if ai.gap(m, 0, i) < 0x2BC:
        m.sw(LANDED_ON, i)
        m.sw(END, 1)
