"""Host-side state and identity files for run_rc_h2.sh (H1 run_rc_b2.sh)."""
import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'
IMPL = 'h2c_c4j' if PPA == 'h2c' else 'p860x590k5r'
WD = f'/work/ppa/{PPA}/{IMPL}'


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data):
    with Path(path).open('x') as f:
        json.dump(data, f, indent=2)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def metrics(tag):
    # Use the signoff verdict's metric checks verbatim for post and STA.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'signoff'))
    from signoff_verdict import Verdict
    v = Verdict(Path('signoff') / tag)
    v.run_metrics(tag)
    return {k: c for k, c in v.checks.items() if k.startswith(('post:', 'sta:'))}


def check(tag):
    relevant = metrics(tag)
    write(Path('rc') / tag / 'metrics_check.json', relevant)
    if not relevant or not all(c['pass'] for c in relevant.values()):
        raise SystemExit('post or 3-RC STA metrics failed')


def source_odb(tag, require_sta):
    """Validate a prior post run from the implementation directory."""
    post = Path('signoff') / tag
    info = read(post / 'post_input.json')
    if (info['dry_run'] is not False or info['impl'] != IMPL or info['tag'] != tag
            or read('config_route.json')['DESIGN_NAME'] != TOP
            or read(post / 'state_post.json')['odb'] != info['odb']):
        raise SystemExit('dry or mismatched post input')
    odb = PurePosixPath(info['odb']).relative_to(WD)
    if '..' in odb.parts or not Path(odb).stat().st_size or sha(odb) != info['odb_sha256']:
        raise SystemExit('post input ODB mismatch')
    state = Path(info['routed_state']).resolve().relative_to(Path.cwd().resolve())
    runs, run, step, filename = state.parts
    if (runs != 'runs' or not run.startswith('h2_eco_r') or filename != 'state_out.json'
            or not step.endswith('-openroad-detailedrouting')):
        raise SystemExit('unexpected ECO state path')
    route = state.parent / f'{TOP}.odb'
    routed = read(state)
    values = routed['metrics']
    antenna = values.get('antenna__violating__nets', values.get('route__antenna_violation__count'))
    for value in (values.get('route__drc_errors'), antenna):
        if type(value) not in (int, float) or value != 0:
            raise SystemExit('unclean routed state')
    if routed['odb'] != f'{WD}/{route.as_posix()}' or sha(route) != info['odb_sha256']:
        raise SystemExit('ECO route differs from post input')
    result = read(state.with_name('eco_result.json'))
    for key in ('native_DRC', 'antenna_nets'):
        if type(result[key]) is not int or result[key] != 0:
            raise SystemExit(f'unclean route: {result}')
    for log in (Path('eco') / (run.removeprefix('h2_eco_') + '.exit'),
                Path('signoff/logs') / f'{tag}.exit', Path('signoff/logs') / f'{tag}_sta.exit'):
        if log.read_text().strip() != '0':
            raise SystemExit(f'failed stage: {log}')
    for key, item in metrics(tag).items():
        if item['value'] is None or ((require_sta or key.startswith('post:')) and not item['pass']):
            raise SystemExit(f'failed input metric: {key}')
    if require_sta:
        if route != Path(odb) or read(Path('rc') / tag / 'route_sha256.json')[route.as_posix()] != info['odb_sha256']:
            raise SystemExit('RC route identity mismatch')
    return odb.as_posix()


if __name__ == '__main__':
    mode, tag, *args = sys.argv[1:]
    out = Path('rc') / tag
    wd = WD
    if mode in ('rc-input', 'so-input'):
        print(source_odb(tag, mode == 'so-input'))
    elif mode == 'prepare':
        odb, state = args[:2]
        st = read(state)
        hashes = {p: sha(p) for p in args}
        if hashes[odb] != sha(Path('../../..') / Path(st['odb']).relative_to('/work')):
            raise ValueError('frozen ODB differs from input state')
        write(out / 'inputs.json', hashes)
        st.update(odb=f'{wd}/{odb}', metrics={})
        for k in ('def', 'gds', 'klayout_gds', 'spef', 'sdf', 'lib'):
            st.pop(k, None)
        write(out / 'repair.json', st)
        cfg = read('config_route.json')
        if os.environ.get('FV2_TOP') and cfg['DESIGN_NAME'] != TOP:
            raise SystemExit(f'Expected DESIGN_NAME={TOP}')
        cfg['PL_OPTIMIZE_MIRRORING'] = False
        for name in ('repair', 'grt', 'clock'):
            flow = 'RepairDesignPostGRT' if name == 'repair' else 'GlobalRouting'
            cfg['meta'] = {'version': 2, 'flow': ['OpenROAD.' + flow]}
            if name == 'clock':
                cfg.update(RT_MIN_LAYER='met3', RT_MAX_LAYER='met5',
                           RT_CLOCK_MIN_LAYER='met3', RT_CLOCK_MAX_LAYER='met5')
            write(out / f'config_{name}.json', cfg)
    elif mode == 'grt':
        st = read(args[0])
        for k in ('def', 'gds', 'klayout_gds', 'spef'):
            st.pop(k, None)
        for name in ('grt', 'clock'):
            write(out / f'{name}.json', dict(st, odb=f'{wd}/{out}/{name}.odb'))
    elif mode == 'route':
        result = read(args[0])
        write(out / 'route_sha256.json', {p: sha(p) for p in args})
        for key in ('native_DRC', 'antenna_nets'):
            if type(result[key]) is not int or result[key] != 0:
                raise SystemExit(f'unclean route: {result}')
    elif mode == 'finish':
        spef = read(f'signoff/{tag}/state_sta.json')['spef']
        paths = [*args, *(Path('../../..') / Path(p).relative_to('/work') for p in spef.values())]
        write(out / 'sha256.json', dict(inputs=read(out / 'inputs.json'),
                                        outputs={str(p): sha(p) for p in paths}))
    elif mode == 'check':
        check(tag)
    else:
        raise ValueError(mode)
