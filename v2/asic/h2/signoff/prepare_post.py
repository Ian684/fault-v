"""G9 H2 signoff, step 1 inputs (H1 method: W24 cand_gap90x95/signoff/prepare_post_b.py, H0 focus_post_b settings).

Usage (WSL host): python3 prepare_post.py <impl> <routed state_out.json> <odb> <tag> [--dry]
  impl    implementation directory under the ASIC workspace's ppa/<FV2_PPA> (its config_route.json is the base config)
  state   the routed step's state_out.json; signoff requires clean metrics and an ODB matching <odb>
  tag     run tag; writes <impl>/signoff/<tag>/{config_post.json,state_post.json,post_input.json}
  --dry   allow an odb that is not DRC/antenna clean (pre-signoff rehearsal; recorded in post_input.json)
Flow: FillInsertion, KLayout.StreamOut (primary GDS, OverwriteCell), KLayout.DRC (sky130 precheck deck, SRAM included,
floating metal on), OpenROAD.CheckAntennas, OpenROAD.RCX. Nothing outside <impl>/signoff/<tag> is written.
"""
import hashlib, json, os, sys
from pathlib import Path

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

R = Path(os.environ.get('FV2_ASIC_ROOT') or Path.home() / 'fv2_asic')
MACRO = 'sky130_sram_2kbyte_1rw1r_32x512_8'
DECK = '/work/signoff_assets/sky130_core_precheck.drc'
args = [a for a in sys.argv[1:] if not a.startswith('--')]
dry = '--dry' in sys.argv
impl, state_path, odb, tag = args
I = R / 'ppa' / PPA / impl
WD = f'/work/ppa/{PPA}/{impl}'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def host(p):  # /work/... -> host path
    return R / Path(p).relative_to('/work')


out = I / 'signoff' / tag
assert not out.exists(), out
assert (R / DECK.removeprefix('/work/')).exists(), DECK
st = json.loads(Path(state_path).read_text())
odb_host = host(odb) if odb.startswith('/work/') else Path(odb)
digest = sha(odb_host)
if not dry:
    metrics = st.get('metrics', {})
    # CheckAntennas measures the routed nets; the route count can be inherited from GRT.
    antenna_key = ('antenna__violating__nets' if 'antenna__violating__nets' in metrics
                   else 'route__antenna_violation__count')
    for key in ('route__drc_errors', antenna_key):
        value = metrics.get(key)
        if type(value) not in (int, float) or value != 0:
            raise SystemExit(f'Routed state requires {key} == 0, got {value!r}')
    state_odb = st.get('odb')
    if not isinstance(state_odb, str) or not state_odb:
        raise SystemExit('Routed state is missing its ODB path')
    state_odb_host = host(state_odb) if state_odb.startswith('/work/') else Path(state_odb)
    if digest != sha(state_odb_host):
        raise SystemExit(f'Given ODB does not match routed state ODB: {state_odb}')
st.update(odb=odb if odb.startswith('/work/') else f'/work/{odb_host.relative_to(R)}', metrics={})
for k in ('gds', 'klayout_gds', 'mag_gds', 'mag', 'spef', 'def', 'sdf', 'lib'):
    st.pop(k, None)
cfg = json.loads((I / 'config_route.json').read_text())
if os.environ.get("FV2_TOP") and cfg["DESIGN_NAME"] != TOP:
    raise SystemExit(f"Expected DESIGN_NAME={TOP}")
m = cfg['MACROS'][MACRO]
assert len(m['instances']) == 18 and m['gds'] == [f'/work/macros/{MACRO}.orphan_trim_dedup.gds'], m['gds']
cfg.update({
    'meta': {'version': 2, 'flow': ['OpenROAD.FillInsertion', 'KLayout.StreamOut', 'KLayout.DRC',
                                    'OpenROAD.CheckAntennas', 'OpenROAD.RCX']},
    'PRIMARY_GDSII_STREAMOUT_TOOL': 'klayout', 'KLAYOUT_CONFLICT_RESOLUTION': 'OverwriteCell',
    'KLAYOUT_DRC_RUNSET': DECK, 'KLAYOUT_DRC_THREADS': 4,
    'KLAYOUT_DRC_DEFINES': {'feol': 'true', 'beol': 'true', 'offgrid': 'true', 'floating_metal': 'true', 'seal': 'false'},
    'MAGIC_DRC_USE_GDS': True, 'MAGIC_EXT_USE_GDS': True, 'MAGIC_EXT_ABSTRACT_CELLS': [f'^{MACRO}$'],
    # Decap cells (diffusion + poly MOS caps on VPWR/VGND) take the empty row sites before plain fill cells: k5r so1 failed
    # FOM sliding density (185 windows, min 0.288) because NSDM/PSDM block FOM dummy fill in standard-cell rows, so the
    # rows' own diffusion is all the FOM they get (macro-excluded window min 0.205). No signal pins, so STA is unchanged.
    'LVS_INCLUDE_MARCO_NETLISTS': True,
    'DECAP_CELLS': ['sky130_fd_sc_hd__decap_12', 'sky130_fd_sc_hd__decap_8', 'sky130_fd_sc_hd__decap_6',
                    'sky130_fd_sc_hd__decap_4', 'sky130_fd_sc_hd__decap_3'],
    'FILL_CELLS': ['sky130_fd_sc_hd__fill_8', 'sky130_fd_sc_hd__fill_4', 'sky130_fd_sc_hd__fill_2', 'sky130_fd_sc_hd__fill_1'],
    'ERROR_ON_KLAYOUT_DRC': False,
})
out.mkdir(parents=True)
(out / 'config_post.json').write_text(json.dumps(cfg, indent=2) + '\n')
(out / 'state_post.json').write_text(json.dumps(st, indent=2) + '\n')
(out / 'post_input.json').write_text(json.dumps({
    'impl': impl, 'tag': tag, 'routed_state': state_path, 'odb': st['odb'], 'odb_sha256': digest,
    'dry_run': dry, 'note': 'pre-signoff rehearsal: input is not antenna clean' if dry else 'signoff input',
    'deck': DECK, 'config_base': f'{WD}/config_route.json'}, indent=2) + '\n')
print('H2_POST_INPUT_READY', tag, digest, 'dry' if dry else 'signoff')
