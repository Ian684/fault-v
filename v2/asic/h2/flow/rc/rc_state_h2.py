"""Host-side state and identity files for run_rc_h2.sh (H1 run_rc_b2.sh)."""
import hashlib
import json
import sys
from pathlib import Path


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


def check(tag):
    # Use the signoff verdict's metric checks verbatim for post and STA.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'signoff'))
    from signoff_verdict import Verdict
    v = Verdict(Path('signoff') / tag)
    v.run_metrics(tag)
    relevant = {k: c for k, c in v.checks.items() if k.startswith(('post:', 'sta:'))}
    write(Path('rc') / tag / 'metrics_check.json', relevant)
    if not relevant or not all(c['pass'] for c in relevant.values()):
        raise SystemExit('post or 3-RC STA metrics failed')


if __name__ == '__main__':
    mode, tag, *args = sys.argv[1:]
    out = Path('rc') / tag
    wd = '/work/ppa/h2/p860x590k5r'
    if mode == 'prepare':
        odb, state = args[:2]
        st = read(state)
        hashes = {p: sha(p) for p in args}
        if hashes[odb] != sha(Path('../../..') / Path(st['odb']).relative_to('/work')):
            raise ValueError('frozen ODB differs from r8 state')
        write(out / 'inputs.json', hashes)
        st.update(odb=f'{wd}/{odb}', metrics={})
        for k in ('def', 'gds', 'klayout_gds', 'spef', 'sdf', 'lib'):
            st.pop(k, None)
        write(out / 'repair.json', st)
        cfg = read('config_route.json')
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
