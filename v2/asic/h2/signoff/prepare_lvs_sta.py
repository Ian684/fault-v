"""G9 H2 signoff, inputs for 3-RC STA and core/pin-interface LVS after the post run (H1 prepare_sta_b.py + prepare_lvs_b.py).

Usage (WSL host): python3 prepare_lvs_sta.py <impl> <tag>
Needs: signoff/<tag>/runs/<tag> (post run, exit 0), signoff/<tag>/sdc/{constraints_reviewed.sdc,timing_extra.tcl} (gen_signoff_sdc.py on
the filled netlist), signoff/<tag>/core_lvs.gds + badpin_lvs.gds + core_lvs_view.json (build_core_lvs_view.py).
Writes signoff/<tag>/{config_sta3,state_sta,config_lvs,state_lvs,state_lvs_bad,config_ir,state_ir,config_density,state_density}.json.
"""
import hashlib, json, sys
from pathlib import Path

R = Path.home() / 'fv2_asic'
impl, tag = sys.argv[1:3]
I = R / 'ppa/h2' / impl
WD = f'/work/ppa/h2/{impl}'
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
fill = one('*-openroad-fillinsertion')
rcx = json.loads((one('*-openroad-rcx') / 'state_out.json').read_text())
nl = f'{WD}/signoff/{tag}/runs/{tag}/{fill.name}/fault_v_asic_top.nl.v'
assert rcx['nl'] == nl, rcx['nl']
sdc, extra = S / 'sdc/constraints_reviewed.sdc', S / 'sdc/timing_extra.tcl'
assert sdc.exists() and extra.exists()
spef = {f'{rc}_tt_025C_1v80': rcx['spef'][f'{rc}_*'] for rc in ('nom', 'min', 'max')}
for p in spef.values():
    assert (R / Path(p).relative_to('/work')).stat().st_size > 1_000_000, p

post = json.loads((S / 'config_post.json').read_text())
h1sta = json.loads((R / 'h1ref/config_sta3.json').read_text())   # H1 STA config (reproduced in h1repro)
sta = dict(h1sta)
sta['MACROS'] = {MACRO: dict(h1sta['MACROS'][MACRO], instances=post['MACROS'][MACRO]['instances'])}
sta.update(PNR_SDC_FILE=f'{WD}/signoff/{tag}/sdc/constraints_reviewed.sdc',
           SIGNOFF_SDC_FILE=f'{WD}/signoff/{tag}/sdc/constraints_reviewed.sdc',
           STA_EXTRA_CORNER_TCL_FILE=f'{WD}/signoff/{tag}/sdc/timing_extra.tcl')
assert sta['STA_CORNERS'] == ['nom_tt_025C_1v80', 'min_tt_025C_1v80', 'max_tt_025C_1v80']

view = json.loads((S / 'core_lvs_view.json').read_text())
gds = one('*-klayout-streamout') / 'fault_v_asic_top.gds'
assert sha(gds) == view['manufacturing_source_GDS_sha256']
assert len(view['pin_names']) == 125 and view['SRAM_instances'] == 18
assert sha(S / 'core_lvs.gds') == view['LVS_only_view_sha256']
assert sha(S / 'badpin_lvs.gds') == view['intentional_bad_pin_view_sha256']
st_lvs = json.loads((one('*-klayout-drc') / 'state_out.json').read_text())
st_lvs.pop('spef', None); st_lvs['metrics'] = {}
lvs = dict(post, meta={'version': 2, 'flow': ['Magic.SpiceExtraction', 'Netgen.LVS']})
outs = {'config_sta3.json': sta, 'state_sta.json': {'nl': nl, 'spef': spef, 'metrics': {}}, 'config_lvs.json': lvs,
        # H1 week25_signoff config_ir.json / config_density.json: the post config with a one-step flow
        'config_ir.json': dict(post, meta={'version': 2, 'flow': ['OpenROAD.IRDropReport']}),
        'config_density.json': dict(post, meta={'version': 2, 'flow': ['KLayout.Density']}),
        'state_ir.json': dict(rcx, metrics={}),
        'state_density.json': dict(st_lvs)}
for name, g in (('state_lvs.json', 'core_lvs.gds'), ('state_lvs_bad.json', 'badpin_lvs.gds')):
    outs[name] = dict(st_lvs, gds=f'{WD}/signoff/{tag}/{g}', klayout_gds=f'{WD}/signoff/{tag}/{g}')
for name, v in outs.items():
    p = S / name
    assert not p.exists(), p
    p.write_text(json.dumps(v, indent=2) + '\n')
print('H2_STA_LVS_INPUT_READY', tag, view['LVS_only_view_sha256'])
