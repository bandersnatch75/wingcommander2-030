#!/usr/bin/env python3
# Inventory of a copy of the game (folder "game" of GOG) : name, size, md5 of each file
# useful to the game (executables, GAMEDAT ; not the PDFs nor the configuration of DOSBox).
# The manifest (names and fingerprints, no data of the game) is versioned : it is used to
# recognise a known version of the game provided by the player.
# Usage : manifest.py GAME_FOLDER [output.txt]
import hashlib, sys
from pathlib import Path

IGNORES = {".pdf", ".conf"}

def files(root):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() not in IGNORES and not p.name.startswith("."):
            yield p

def main():
    root = Path(sys.argv[1])
    lines = []
    for p in files(root):
        d = p.read_bytes()
        name = p.relative_to(root).as_posix().upper()
        lines.append(f"{name:24s} {len(d):8d} {hashlib.md5(d).hexdigest()}")
    wctext = "\n".join(lines) + "\n"
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(wctext)
    else:
        sys.stdout.write(wctext)
    total = sum(int(l.split()[1]) for l in lines)
    print(f"{len(lines)} files, {total} bytes", file=sys.stderr)

if __name__ == "__main__":
    main()
