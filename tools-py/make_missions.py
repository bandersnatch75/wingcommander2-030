#!/usr/bin/env python3
# The missions of the campaign : build/campaign/hd/DATA/Mssm.DAT (series ss, mission m : 0 to 3), read by FLIGHT.PRG (src/fly.s -DCAMP_CHILD),
# run by CAMP.PRG (src/campaign.i) with the mission on its command line. Each : the state where the original starts that flight
# (start_state.py : the bench, "Origin s m"), its data (make_fly.py). Data of the player's copy : never distributed. Usage : make_missions.py [-f]
# [-a] [SSM...] (default : all ; -f : made again ; -a : FLIGHT.PRG assembled and the data copied only) ; 6 at a time. HDN=folder : there ;
# OPTS : options of the assembler (tests : -DCAMP_AUTO=n : F10 by itself after n steps). SOURCE=x : the start made by the model
# (tools-py/wc/mstate.py, from WC2.EXE and the player's files ; the bench's start.npz only for the gameflow's words and the seed), the
# data split : DATA\FLIGHT.DAT and each mission's own DATA\Mssm.DAT (tools-py/make_flight.py ; all 48 at once).
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, HD = ROOT / "build/campaign/data", ROOT / os.environ.get("HDN", "build/campaign/hd")
MAIN = ROOT / "build/campaign/hd"
ALL = [f"{s:02d}{m}" for s in range(1, 13) for m in range(4)]
SOURCE = os.environ.get("SOURCE", "m")                              # (x : the mission's start made by the model, mstate.py ; m : the bench's)


def make(name, again, only):
    d = DATA / name
    d.mkdir(parents=True, exist_ok=True)
    log = open(d / "log.txt", "w")

    def run(*a):
        return subprocess.run([str(x) for x in a], cwd=ROOT, stdout=log, stderr=log).returncode == 0
    old = not (d / "fly.i").exists() or (d / "fly.i").stat().st_mtime < max((ROOT / x).stat().st_mtime for x in
                                                                          ("tools-py/make_fly.py", "tools-py/wc/state68.py"))
    if not only and (again or old):
        if again or not (d / f"{SOURCE}{name}.json").exists():
            if not run(sys.executable, "tools-py/wc/start_state.py", f"{SOURCE}{name}"):
                return name, "no state"
        if not run(sys.executable, "tools-py/make_fly.py", d, f"{SOURCE}{name}"):
            return name, "no data"
    layout = [x for x in (d / "fly.i").read_text().splitlines()[1:] if not x.startswith("P_SIZE")]
    common = [x for x in (ROOT / "build/data/fly.i").read_text().splitlines()[1:] if not x.startswith("P_SIZE")]
    if layout != common:
        return name, "its constants are not build/data/fly.i's"
    dat = HD / "DATA" / f"M{name}.DAT"
    dat.write_bytes((d / "fly.bin").read_bytes())
    (HD / f"M{name}.PRG").unlink(missing_ok=True)                  # (the programs of before : a mission each)
    return name, f"{dat.stat().st_size} bytes"


def flight():
    """FLIGHT.PRG : the campaign's flight (the data of the mission read from DATA\\Mssm.DAT) ; FLIGHT8.PRG : the TT's (-DSCREEN8, 8 bits)."""
    for name, opts in (("FLIGHT.PRG", []), ("FLIGHT8.PRG", ["-DSCREEN8=1"])):
        prg = HD / name
        prg.unlink(missing_ok=True)
        r = subprocess.run(["tools/bin/vasmm68k_mot", "-m68030", "-Ftos", "-tos-flags=7", "-quiet", "-DCAMP_CHILD=1", *opts, *os.environ.get("OPTS", "").split(),
                            "-I", "src", "-I", "build/data", "-o", str(prg), "src/fly.s"], cwd=ROOT)
        if r.returncode:
            return False
    return True


def main():
    (HD / "DATA").mkdir(parents=True, exist_ok=True)
    subprocess.run(["make", "-s", "build/data/fly.i", "build/data/opl68tab.i"], cwd=ROOT, check=True)
    if not flight():
        sys.exit("FLIGHT.PRG not assembled")
    names = [a for a in sys.argv[1:] if a[0] != "-"] or ALL
    if SOURCE == "x":                                               # (DATA\FLIGHT.DAT, the 48 DATA\Mssm.DAT : make_flight.py)
        def state(n):
            d = DATA / n
            d.mkdir(parents=True, exist_ok=True)
            if "-f" in sys.argv or not (d / f"x{n}.json").exists():
                r = subprocess.run([sys.executable, "tools-py/wc/start_state.py", f"x{n}"], cwd=ROOT, capture_output=True)
                return n, "no state" if r.returncode else "state"
            return n, "state kept"
        if "-a" not in sys.argv:
            with ThreadPoolExecutor(6) as p:
                for n, r in p.map(state, ALL):
                    if r == "no state":
                        print(n, r, flush=True)
            subprocess.run([sys.executable, "tools-py/make_flight.py", MAIN / "DATA"], cwd=ROOT, check=True)
            subprocess.run([sys.executable, "tools-py/wc/mstart68.py", "inputs"], cwd=ROOT, check=True)
            for old in (MAIN / "DATA").glob("M[0-9][0-9][0-9].DAT"):   # (the 68030 makes the mission's start : src/mstart.i)
                old.unlink()
        if HD != MAIN:                                              # (a test's own drive : the files made on the main one)
            import shutil
            for old in (HD / "DATA").glob("M[0-9][0-9][0-9].DAT"):
                old.unlink()
            for p in [MAIN / "DATA" / "FLIGHT.DAT", *(MAIN / "DATA").glob("CPIT*.DAT")]:
                shutil.copy(p, HD / "DATA" / p.name)
        return
    with ThreadPoolExecutor(6) as p:
        for n, r in p.map(lambda n: make(n, "-f" in sys.argv, "-a" in sys.argv), names):
            print(n, r, flush=True)


if __name__ == "__main__":
    main()
