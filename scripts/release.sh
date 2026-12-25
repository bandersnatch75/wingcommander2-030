#!/bin/bash
# Release archive (bring your own GOG copy) : WC2.PRG (CAMP with the sound's choice : the title, the menus, the campaign, the
# installer), SO1.PRG and SO2.PRG (the same for Special Operations 1 and 2), FLIGHT.PRG, FLIGHT8.PRG (the TT's flight), FSCENE.PRG (the scenes inside a flight), README.TXT, LICENSE.TXT and
# LGPL.TXT (CR/LF), in a WC2 folder, zipped into build/release/wingcommander2-030-VERSION.zip ; DATA\ holds only SAMPLES.DAT (the
# music with samples, BETA : FluidR3's samples, MIT, FLUIDR3.TXT) : the rest is made by the first start from the player's WC2.EXE,
# SO1.EXE, SO2.EXE, GAMEDAT\. Checked : no change left in what the release is built from (src, scripts, tools-py, readme, licences),
# readme.txt of this version, nothing of the copy in the files nor in the tree of HEAD (tools-py/audit_release.py --head).
# Usage : scripts/release.sh VERSION   (then scripts/release-check.sh, git tag -a vVERSION, git push, gh release create)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
VERSION="${1:?usage : scripts/release.sh VERSION}"
grep -q "version $VERSION " readme.txt || { echo "readme.txt : not version $VERSION" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no -- src scripts tools-py/*.py tools-py/wc/make_*.py tools-py/wc/sampler.py Makefile readme.txt LICENSE LICENSE-LGPL)" ] || { echo "uncommitted changes" >&2; exit 1; }
make -s build/data/fly.i build/data/opl68tab.i build/data/opl_tab.bin build/data/opl.dsp build/data/loader.boot build/data/osam.dsp build/data/smtab.i build/data/SAMPLES.DAT < /dev/null > /dev/null || { echo "build failed" >&2; exit 1; }
for c in "" 1 2; do CAMPAIGN=$c tools/venv/bin/python tools-py/wc/make_cmtext.py > /dev/null || exit 1; done
OUT="$ROOT/build/release"; D="$OUT/WC2"
rm -rf "$OUT"; mkdir -p "$D"
A=(tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -I src -I build/data)
"${A[@]}" -DCAMPAIGN=1 -DSND_MENU -o "$D/WC2.PRG" src/play.s || exit 1
for c in 1 2; do "${A[@]}" -DCAMPAIGN=1 -DSND_MENU -DCM_CAMPAIGN=$c -o "$D/SO$c.PRG" src/play.s || exit 1; done
"${A[@]}" -DFLIGHT_CHILD=1 -o "$D/FSCENE.PRG" src/play.s || exit 1
"${A[@]}" -DCAMP_CHILD=1 -o "$D/FLIGHT.PRG" src/fly.s || exit 1
"${A[@]}" -DCAMP_CHILD=1 -DSCREEN8=1 -o "$D/FLIGHT8.PRG" src/fly.s || exit 1
sed 's/$/\r/' readme.txt > "$D/README.TXT"
sed 's/$/\r/' LICENSE > "$D/LICENSE.TXT"
sed 's/$/\r/' LICENSE-LGPL > "$D/LGPL.TXT"
mkdir -p "$D/DATA" && cp build/data/SAMPLES.DAT "$D/DATA/"
sed 's/$/\r/' tools/soundfonts/FluidR3_GM.copyright > "$D/FLUIDR3.TXT"
tools/venv/bin/python -I -B tools-py/audit_release.py --head "$D"/* "$D"/DATA/* || { echo "data of the copy found" >&2; exit 1; }
( cd "$OUT" && md5 -r WC2/*.* WC2/DATA/* > MD5.TXT && zip -q -X -r "wingcommander2-030-$VERSION.zip" WC2 )
cat "$OUT/MD5.TXT"; ls -l "$OUT/wingcommander2-030-$VERSION.zip"
