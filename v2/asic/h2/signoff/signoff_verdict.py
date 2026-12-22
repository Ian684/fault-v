"""Evaluate H2 metrics and fill reports on the host and record their SHA-256 digests."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

ANTENNA_METRICS = ('route__antenna_violation__count', 'antenna__violating__nets')
STA_CORNERS = ('nom_tt_025C_1v80', 'min_tt_025C_1v80', 'max_tt_025C_1v80')
STA_ZERO = ('timing__setup_vio__count', 'timing__hold_vio__count',
            'design__max_slew_violation__count', 'design__max_cap_violation__count',
            'design__max_fanout_violation__count')
STA_SLACK = ('timing__setup__ws', 'timing__hold__ws')


def numeric(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f'non-finite number: {value}')
    return result


class Verdict:
    def __init__(self, directory):
        self.directory = directory
        self.checks = {}
        self.file_sha256 = {}

    def check(self, name, value, rule, passed):
        self.checks[name] = {'value': value, 'rule': rule, 'pass': passed}

    def passed(self):
        return all(check['pass'] for check in self.checks.values())

    def read(self, name, *, json_object=True):
        try:
            data = (self.directory / name).read_bytes()
            self.file_sha256[name] = hashlib.sha256(data).hexdigest()
            if json_object:
                value = json.loads(data, parse_float=finite_float, parse_constant=finite_float)
                if not isinstance(value, dict):
                    raise ValueError('expected a JSON object')
            else:
                value = data.decode('utf-8', errors='replace')
        except (OSError, ValueError) as exc:
            self.check(name, str(exc), 'file is readable and valid', False)
            return {} if json_object else None
        self.check(name, self.file_sha256[name], 'file is readable and valid', True)
        return value

    def fill(self):
        for filename, key in (
            ('sliding_density.json', 'all_numeric_density_checks_pass'),
            ('dummy_grid.json', 'screen_pass'),
            ('fom_geometry.json', 'screen_pass'),
        ):
            path = f'fill/reports/{filename}'
            value = self.read(path).get(key)
            self.check(f'{path}:{key}', value, 'is true', value is True)
        path = 'fill/reports/fill_beol.rdb'
        rdb = self.read(path, json_object=False)
        # Match the H1 closure evaluator's KLayout report tag counts.
        items = rdb.count('<item>') if rdb is not None else None
        categories = rdb.count('<category>') if rdb is not None else None
        self.check(f'{path}:items', items, '== 0', items == 0)
        self.check(f'{path}:categories', categories, '> 50', categories is not None and categories > 50)

    def run_metrics(self, tag):
        def metrics(suffix):
            return self.read(f'runs/{tag}{suffix}/final/metrics.json')

        post = metrics('')
        drc = post.get('klayout__drc_error__count')
        self.check('post:klayout__drc_error__count', drc, '== 0', numeric(drc) and drc == 0)
        antenna_keys = [key for key in ANTENNA_METRICS if key in post]
        self.check('post:antenna_metric_keys', antenna_keys, 'at least one antenna count is present', bool(antenna_keys))
        for key in antenna_keys:
            value = post[key]
            self.check(f'post:{key}', value, '== 0', numeric(value) and value == 0)

        sta = metrics('_sta')
        for key in (*STA_ZERO, *STA_SLACK):
            keys = {key, *(f'{key}__corner:{corner}' for corner in STA_CORNERS)}
            keys.update(k for k in sta if k.startswith(f'{key}__corner:'))
            for metric in sorted(keys):
                value = sta.get(metric)
                if key in STA_ZERO:
                    self.check(f'sta:{metric}', value, '== 0', numeric(value) and value == 0)
                else:
                    self.check(f'sta:{metric}', value, '>= 0', numeric(value) and value >= 0)

        key = 'design__lvs_error__count'
        lvs = metrics('_lvs').get(key)
        self.check(f'lvs:{key}', lvs, '== 0', numeric(lvs) and lvs == 0)
        bad = metrics('_lvs_bad').get(key)
        self.check(f'lvs_bad:{key}', bad, '> 0', numeric(bad) and bad > 0)
        # The count stays 0 when only the top-level pins fail to match (an open supply does that), so netgen's own last word counts too.
        for step, match in (('_lvs', True), ('_lvs_bad', False)):
            reports = sorted(self.directory.glob(f'runs/{tag}{step}/*-netgen-lvs/reports/lvs.netgen.rpt'))
            name = reports[0].relative_to(self.directory).as_posix() if len(reports) == 1 else f'runs/{tag}{step}/<one>-netgen-lvs/reports/lvs.netgen.rpt'
            found = re.findall(r'^Final result: (.*?)\s*$', self.read(name, json_object=False) or '', re.M)
            final = found[-1] if found else None
            self.check(f'{step[1:]}:netgen_final_result', final, 'is "Circuits match uniquely."' if match else 'is another final result',
                       final is not None and (final == 'Circuits match uniquely.') == match)
        ir = metrics('_ir').get('ir__drop__worst')
        self.check('ir:ir__drop__worst', ir, 'is a reported finite number', numeric(ir))
        # The metric covers the power net only, and a wrong SDC (no clock) still gives a number: read both nets and compare the power with STA.
        reports = sorted(self.directory.glob(f'runs/{tag}_ir/*-openroad-irdropreport/irdrop.rpt'))
        name = reports[0].relative_to(self.directory).as_posix() if len(reports) == 1 else f'runs/{tag}_ir/<one>-openroad-irdropreport/irdrop.rpt'
        text = self.read(name, json_object=False) or ''
        nets = re.findall(r'^Net +: (\S+)$.*?^Total power +: (\S+) W$.*?^Worstcase IR drop: (\S+) V$', text, re.M | re.S)
        drops = {net: float(drop) for net, _, drop in nets}
        self.check('ir:worst_drop_by_net', drops, 'power and ground net, both finite', len(drops) == 2 and all(map(math.isfinite, drops.values())))
        power, total = [float(p) for _, p, _ in nets], sta.get('power__total')
        self.check('ir:total_power', {'ir': power, 'sta': total}, 'IR power within 5 % of the STA power',
                   len(power) == 2 and numeric(total) and all(abs(p - total) <= 0.05 * total for p in power))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('impl')
    parser.add_argument('tag')
    parser.add_argument('--root', type=Path, default=Path(os.environ.get('FV2_ASIC_ROOT') or Path.home() / 'fv2_asic'))
    parser.add_argument('--step', nargs=2, action='append', default=[], metavar=('NAME', 'STATUS'),
                        help='include an orchestration step status in the verdict')
    args = parser.parse_args()
    directory = args.root.expanduser() / 'ppa' / PPA / args.impl / 'signoff' / args.tag
    if TOP == 'fault_v_h2c_top':
        print('H2C metric screen only. TO CHECK Wishbone timing and PORTING_NOTES.md before qualification.')
    verdict = Verdict(directory)
    verdict.run_metrics(args.tag)
    verdict.fill()
    for name, status in args.step:
        verdict.check(f'chain:{name}', status, 'exit status == 0', status == '0')
    passed = verdict.passed()
    result = 'PASS' if passed else 'FAIL'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'verdict.json').write_text(json.dumps({
        'impl': args.impl, 'tag': args.tag, 'verdict': result,
        'checks': verdict.checks, 'file_sha256': verdict.file_sha256,
    }, indent=2) + '\n', encoding='utf-8')
    print(f'SIGNOFF_VERDICT {result}')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
