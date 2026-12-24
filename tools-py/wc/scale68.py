#!/usr/bin/env python3
# src/scale.i (68030) executed in Unicorn (68040, on the host) and compared with the model scale.py :
# thousands of cases in a few seconds, without Hatari (fast check while writing ;
# the reference test remains scripts/scale_test.sh, in Hatari). The routine is assembled as a
# raw binary (a single section, at $1000) in build/u68/.
#   scale68.py [N [SEED [BPP [SMIN SMAX [STRAIGHT]]]]] (scales 8.8 from SMIN to SMAX - 1 ; STRAIGHT = 1 :
#   angles 0, 90, 180, 270 too)
import os
import struct
import subprocess
import sys
from pathlib import Path
import numpy as np
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import UC_CPU_M68K_M68040, UC_M68K_REG_A0, UC_M68K_REG_A7

sys.path.insert(0, str(Path(__file__).parent))
import scale
import test_scale as T
from images import collection

ROOT = scale._ROOT
FOLDER = ROOT / "build/u68"
VARS = ["scl_x", "scl_y", "scl_s", "scl_angle", "scl_flags", "scl_clip", "scl_state", "scl_target",
        "scl_trig", "scl_palette", "scl_nboite"]
TRIG, PAL, IMG, TARGET, STACK, RETURN = 0x300000, 0x301000, 0x310000, 0x100000, 0x7FFFC, 0x900


def assemble(bpp):
    FOLDER.mkdir(parents=True, exist_ok=True)
    src = os.environ.get("SCL_SRC", ROOT / "src/scale.i")
    bss = []

    def no_sections(f):           # a single section, like the .PRG : variables (bss) at the end
        out, in_bss = [], False
        for l in Path(f).read_text().splitlines():
            if l.startswith("\tsection"):
                in_bss = "bss" in l
                continue
            if l.startswith("\tinclude\t"):
                out += no_sections(ROOT / "src" / l.split('"')[1])
                continue
            (bss if in_bss else out).append(l)
        return out
    body = no_sections(src)
    (FOLDER / "scale_u.i").write_text("\n".join(body + ["\teven"] + bss))
    (FOLDER / "scale_u.s").write_text(
        f"SCL_BPP\tequ\t{bpp}\nSCL_LINE\tequ\t{320 * bpp}\n\torg\t$1000\n\tdc.w\t$4ef9\n"
        f"\tdc.l\tscl_draw\n\tdc.l\t{','.join(VARS + ['scl_missing'])}\n"
        f"\tinclude\t\"scale_u.i\"\n")
    subprocess.run([str(ROOT / "tools/bin/vasmm68k_mot"), "-m68030", "-Fbin", "-quiet", "-o",
                    str(FOLDER / "echu.bin"), str(FOLDER / "scale_u.s")], check=True)
    return (FOLDER / "echu.bin").read_bytes()


class M68:
    def __init__(self, bpp=1):
        self.bpp = bpp
        code = assemble(bpp)
        self.mu = mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        mu.ctl_set_cpu_model(UC_CPU_M68K_M68040)
        mu.mem_map(0, 0x400000)
        mu.mem_write(0x1000, code)
        names = VARS + ["scl_missing"]
        self.addr = dict(zip(names, struct.unpack(f">{len(names)}L", code[6:6 + 4 * len(names)])))
        cos, sin = scale.tables_trigo()
        mu.mem_write(TRIG, bytes(cos) + bytes(sin))
        mu.mem_write(PAL, b"".join(struct.pack(">H", i) for i in range(256)))   # identity palette
        for name, v in (("scl_target", TARGET), ("scl_trig", TRIG), ("scl_palette", PAL)):
            mu.mem_write(self.addr[name], struct.pack(">L", v))
        mu.mem_write(RETURN, b"\x4e\x71")

    def draw(self, img, x, y, s, angle, flags, clip, state):
        mu, a = self.mu, self.addr
        mu.mem_write(IMG, img)
        mu.mem_write(TARGET, (b"\xff" if self.bpp == 1 else b"\x00\xff") * 64000)
        for name, v in (("scl_x", x), ("scl_y", y), ("scl_s", s), ("scl_angle", angle),
                       ("scl_flags", flags), ("scl_state", state)):
            mu.mem_write(a[name], struct.pack(">H", v & 0xFFFF))
        mu.mem_write(a["scl_clip"], struct.pack(">4H", *[c & 0xFFFF for c in clip]))
        mu.mem_write(STACK, struct.pack(">L", RETURN))
        mu.reg_write(UC_M68K_REG_A0, IMG)
        mu.reg_write(UC_M68K_REG_A7, STACK)
        mu.emu_start(0x1000, RETURN, count=50_000_000)
        im = np.frombuffer(bytes(mu.mem_read(TARGET, 64000 * self.bpp)),
                           np.uint8 if self.bpp == 1 else ">u2").reshape(200, 320).astype(np.int32)
        self.missing = "scl_missing" in a and struct.unpack(">H", mu.mem_read(a["scl_missing"], 2))[0]
        return im, struct.unpack(">H", mu.mem_read(a["scl_state"], 2))[0]


def check(n=1000, seed=1, bpp=1, smin=2, smax=256, rights=0, show=5):
    m, case, bls = M68(bpp), T.shoot(n, seed, smin, smax, rights), T.images()
    wrong = missing = 0
    for k, c in enumerate(case):
        b = bls[c["block"]][1]
        me, e = m.draw(T.image_preparee(b, collection(b)[c["index"]]), c["x"], c["y"], c["s"],
                            c["angle"], c["flags"], c["clip"], c["state"])
        if m.missing:                # (drawing not yet written in 68030)
            missing += 1
            continue
        ref, er = T.expected(c, bls)
        d = int((me != ref).sum())
        if d or e != er:
            wrong += 1
            if wrong <= show:
                print(f"  case {k} : {d} pixels, state {e} (expected {er}) ; {c}")
    print(f"{n} cases, {wrong} with a gap" + (f", {missing} not handled yet (turned enlargement in 8 bits)" if missing else ""))
    return wrong


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]]
    sys.exit(1 if check(*a) else 0)
