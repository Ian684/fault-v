#!/bin/bash
# Derive sky130_fill_interaction_wp.drc from the tiled fill deck (sky130_fill_interaction_tiled.drc). One change of the checks, no limit
# touched (and the number of threads can be given):
# li.1/li.3 select whole LI polygons (outside or crossing areaid:ce). With 70 um tiles every tile decided that for the piece it saw,
# so a wordline strap crossing the core marker was dropped in some tiles and kept in others. Cut ends then gave false li.1 markers
# (H2C so2: 72 inside one SRAM), and a narrow spot in a dropped tile was not checked at all. The selection now runs on the whole
# chip ("flat"), the width and space checks on tiles as before. "and(li)" hands the same area over in tile-sized pieces: every tile
# merges its pieces again with the 5 um border, while a merged supply rail with 14,000 points would be read whole by each tile
# (H2C: li.1 7 s instead of 165 s, li.3 162 s with 6 threads instead of over 11 minutes, unfinished). The cuts are exact for Manhattan
# shapes; the deck stops if the selection holds others.
# A small layout with known errors is then run through both decks; the new one must find exactly the planted ones.
# Usage (WSL): bash mk_beol_deck.sh
set -euo pipefail
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; A=$R/signoff_assets; a=$A/sky130_fill_interaction_tiled.drc; b=$A/sky130_fill_interaction_wp.drc
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
T=$(mktemp -d "$R/beol_deck.XXXXXX"); trap 'rm -rf "$T"' EXIT
python3 - "$a" "$T/new.drc" <<'PY'
import sys
s = open(sys.argv[1]).read()
old = """    li_outside_or_touching_areaidce =
        (li.outside(areaid_ce)).or(
            li.interacting(areaid_ce).not(li.inside(areaid_ce))
        )
"""
assert s.count(old) == 1 and s.count("\ntiles(70.um)\ntile_borders(5.um)\n") == 1 and s.count('\n$thr = "2"\n') == 1
s = s.replace('\n$thr = "2"\n', '\n$thr ||= "2"\n')  # -rd thr=n was overwritten here
open(sys.argv[2], 'w').write(s.replace(old, "    flat\n" + old +
                                       "    raise 'li with slanted edges' unless li_outside_or_touching_areaidce.non_rectilinear.is_empty?\n"
                                       "    tiles(70.um)\n    tile_borders(5.um)\n"
                                       "    li_outside_or_touching_areaidce = li_outside_or_touching_areaidce.and(li)\n"))
PY
cat > "$T/control.py" <<'PY'
import pya
l = pya.Layout(); l.dbu = .001; t = l.create_cell('fault_v_h2c_top')
li, ce, die = l.layer(67, 20), l.layer(81, 2), l.layer(235, 4)
box = lambda i, *b: t.shapes(i).insert(pya.DBox(*b).to_itype(l.dbu))
box(die, 0, 0, 700, 100); box(ce, 100, 10, 600, 60)
box(li, 20, 20, 300, 20.18); box(li, 300, 20, 301, 20.15); box(li, 301, 20, 580, 20.18)  # crosses the marker, 0.15 um neck 200 um inside
box(li, 20, 30, 580, 30.18); box(li, 330.1, 29.96, 330.61, 30.22); box(li, 331, 30, 331.2, 30.4)  # crosses, legal, with blobs like the SRAM strap
box(li, 200, 40, 400, 40.15)   # inside the marker: 0.14 um is enough
box(li, 20, 80, 60, 80.15)     # outside: 0.15 um is an error
box(li, 20, 70, 580, 70.18); box(li, 20, 70.48, 580, 70.66); box(li, 420, 70.18, 421, 70.33)  # outside: 0.15 um space at a bump
box(li, 20, 34, 640, 34.18); box(li, 20, 34.48, 640, 34.66); box(li, 450, 34.33, 451, 34.48)  # the same between two crossing straps
box(li, 210, 45, 400, 45.18); box(li, 210, 45.33, 400, 45.51)  # inside the marker: 0.15 um space is enough
for k in range(400): box(li, 110+k*1.2, 50, 110.2+k*1.2, 50.18)
l.write('control.gds')
PY
dk() { docker run --rm --user "$(id -u):$(id -g)" --memory=2000m --cpus=4 --network none -v "$R:/work:ro" -v "$T:/t" -w /t "$image" "$@"; }
dk python3 control.py
for d in "$a" "$T/new.drc"; do
    n=$(basename "$d" .drc); p=$d; [ "$d" = "$a" ] && p=/work/signoff_assets/$(basename "$a") || p=/t/new.drc
    dk klayout -b -r "$p" -rd input=/t/control.gds -rd top_cell=fault_v_h2c_top -rd report="/t/$n.rdb" > "$T/$n.log" 2>&1 || { tail -5 "$T/$n.log"; exit 1; }
done
python3 - "$T" <<'PY'
import re, sys
def spots(name, rule):
    t = open(f'{sys.argv[1]}/{name}.rdb').read(); out = set()
    for i in re.findall(r'<item>.*?</item>', t, re.S):
        if f"'{rule}'" in i:
            v = re.findall(r'(-?[\d.]+),(-?[\d.]+)', re.search(r'<value>(.*?)</value>', i, re.S)[1])
            out.add((round(min(float(p[0]) for p in v)), round(min(float(p[1]) for p in v))))
    return sorted(out)
want = {'li.1': [(20, 80), (300, 20)], 'li.3': [(420, 70), (450, 34)]}
for rule, spot in want.items():
    old, new = spots('sky130_fill_interaction_tiled', rule), spots('new', rule)
    print(rule, 'old deck', old); print(rule, 'new deck', new)
    assert new == spot, 'the new deck must find the planted errors and nothing else'
PY
if [ -e "$b" ]; then cmp "$T/new.drc" "$b"; else cp "$T/new.drc" "$b"; fi
diff "$a" "$b" || true; sha256sum "$a" "$b"; echo BEOL_DECK_CONTROL_PASS
