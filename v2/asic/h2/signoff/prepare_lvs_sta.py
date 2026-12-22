"""G9 H2 signoff, inputs for 3-RC STA and core/pin-interface LVS after the post run (H1 prepare_sta_b.py + prepare_lvs_b.py).

Usage (WSL host): python3 prepare_lvs_sta.py <impl> <tag> [--stage sta-ir|lvs]
Both stages need the successful post run. STA needs the reviewed SDC and timing Tcl; LVS needs the two LVS views
and their manifest. With no stage option, prepare both sets of inputs.
"""
import argparse, hashlib, json, os
from pathlib import Path

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('impl')
parser.add_argument('tag')
parser.add_argument('--stage', choices=('sta-ir', 'lvs'))
args = parser.parse_args()
impl, tag = args.impl, args.tag
R = Path(os.environ.get('FV2_ASIC_ROOT') or Path.home() / 'fv2_asic')
I = R / 'ppa' / PPA / impl
WD = f'/work/ppa/{PPA}/{impl}'
S = I / 'signoff' / tag
MACRO = 'sky130_sram_2kbyte_1rw1r_32x512_8'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def one(pattern):
    hits = sorted((S / 'runs' / tag).glob(pattern))
    assert len(hits) == 1, (pattern, hits)
    return hits[0]


assert (I / 'signoff/logs' / f'{tag}.exit').read_text().strip() == '0'
post = json.loads((S / 'config_post.json').read_text())
if os.environ.get("FV2_TOP") and post["DESIGN_NAME"] != TOP:
    raise SystemExit(f"Expected DESIGN_NAME={TOP}")
outs = {}
if args.stage in (None, 'sta-ir'):
    fill = one('*-openroad-fillinsertion')
    rcx = json.loads((one('*-openroad-rcx') / 'state_out.json').read_text())
    nl = f'{WD}/signoff/{tag}/runs/{tag}/{fill.name}/{TOP}.nl.v'
    assert rcx['nl'] == nl, rcx['nl']
    sdc, extra = S / 'sdc/constraints_reviewed.sdc', S / 'sdc/timing_extra.tcl'
    assert sdc.exists() and extra.exists()
    spef = {f'{rc}_tt_025C_1v80': rcx['spef'][f'{rc}_*'] for rc in ('nom', 'min', 'max')}
    for p in spef.values():
        assert (R / Path(p).relative_to('/work')).stat().st_size > 1_000_000, p

    h1sta = json.loads((R / 'h1ref/config_sta3.json').read_text())
    sta = dict(h1sta)
    if os.environ.get("FV2_TOP"):
        sta["DESIGN_NAME"] = TOP
        sta["CLOCK_PORT"] = post["CLOCK_PORT"]
    sta['MACROS'] = {MACRO: dict(h1sta['MACROS'][MACRO], instances=post['MACROS'][MACRO]['instances'])}
    sta.update(PNR_SDC_FILE=f'{WD}/signoff/{tag}/sdc/constraints_reviewed.sdc',
               SIGNOFF_SDC_FILE=f'{WD}/signoff/{tag}/sdc/constraints_reviewed.sdc',
               STA_EXTRA_CORNER_TCL_FILE=f'{WD}/signoff/{tag}/sdc/timing_extra.tcl')
    assert sta['STA_CORNERS'] == ['nom_tt_025C_1v80', 'min_tt_025C_1v80', 'max_tt_025C_1v80']
    outs.update({
        'config_sta3.json': sta, 'state_sta.json': {'nl': nl, 'spef': spef, 'metrics': {}},
        # The reviewed SDC, as for STA: the routing SDC names the core's ports, and without a clock the power is only leakage (wrapper ws3).
        'config_ir.json': dict(post, meta={'version': 2, 'flow': ['OpenROAD.IRDropReport']},
                               PNR_SDC_FILE=sta['PNR_SDC_FILE'], SIGNOFF_SDC_FILE=sta['SIGNOFF_SDC_FILE']),
        'state_ir.json': dict(rcx, metrics={}),
    })

if args.stage in (None, 'lvs'):
    view = json.loads((S / 'core_lvs_view.json').read_text())
    gds = one('*-klayout-streamout') / f'{TOP}.gds'
    assert sha(gds) == view['manufacturing_source_GDS_sha256']
    assert len(view['pin_names']) == 125 and view['SRAM_instances'] == 18
    assert sha(S / 'core_lvs.gds') == view['LVS_only_view_sha256']
    assert sha(S / 'badpin_lvs.gds') == view['intentional_bad_pin_view_sha256']
    st_lvs = json.loads((one('*-klayout-drc') / 'state_out.json').read_text())
    st_lvs.pop('spef', None)
    st_lvs['metrics'] = {}
    outs.update({
        'config_lvs.json': dict(post, meta={'version': 2, 'flow': ['Magic.SpiceExtraction', 'Netgen.LVS']}),
        'config_density.json': dict(post, meta={'version': 2, 'flow': ['KLayout.Density']}),
        'state_density.json': dict(st_lvs),
    })
    for name, g in (('state_lvs.json', 'core_lvs.gds'), ('state_lvs_bad.json', 'badpin_lvs.gds')):
        gds_path = f'{WD}/signoff/{tag}/{g}'
        outs[name] = dict(st_lvs, gds=gds_path, klayout_gds=gds_path)

for name in outs:
    assert not (S / name).exists(), S / name
for name, v in outs.items():
    (S / name).write_text(json.dumps(v, indent=2) + '\n')
print('H2_SIGNOFF_INPUT_READY', tag, args.stage or 'sta-ir+lvs')
