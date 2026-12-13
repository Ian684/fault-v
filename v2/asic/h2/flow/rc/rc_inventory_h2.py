"""H1 rc_inventory.py with a flat, named-pin Verilog index for host-side review."""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CORNERS = ('nom', 'min', 'max')
NUM = r'[-+0-9.eE]+'
ROW = re.compile(rf'(\S+)\s+({NUM})\s+({NUM})\s+({NUM})\s+\(VIOLATED\)')
KINDS = {'max slew': 'slew', 'max capacitance': 'cap', 'max fanout': 'fanout'}


def canonical(s):
    return re.sub(r'\\|\s+', '', s)


def index(text):
    text = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', text, flags=re.S)
    pins, masters = {}, {}
    drivers, loads = defaultdict(list), defaultdict(list)
    clocks = {'clk', 'clk_regs'}
    for master, inst, body in re.findall(r'\b(sky130_\w+)\s+([^\s(]+)\s*\((.*?)\)\s*;', text, re.S):
        inst = canonical(inst)
        masters[inst] = master
        for port, expr in re.findall(r'\.(\w+)\s*\(([^()]*)\)', body):
            expr = canonical(expr)
            if not expr or port in ('VPWR', 'VGND', 'VPB', 'VNB'):
                continue
            bits = expr.strip('{}').split(',')
            for i, net in enumerate(reversed(bits)):
                pin = f'{port}[{i}]' if len(bits) > 1 else port
                name = f'{inst}/{pin}'
                pins[name] = net
                if port.lower() in ('clk', 'clk0', 'clk1', 'clkn'):
                    clocks.add(net)
                if port in ('X', 'Y', 'Q', 'Q_N', 'SUM', 'COUT', 'HI', 'LO', 'GCLK', 'dout0', 'dout1') and '__diode_' not in master:
                    drivers[net].append(dict(instance=inst, pin=pin, master=master))
                else:
                    loads[net].append(name)  # includes ANTENNA_*/DIODE
    if not pins:
        raise ValueError('no named sky130 pins')
    return pins, masters, drivers, loads, clocks


def min_paths(text):
    # The endpoint header may only name the flop. Use the final data pin,
    # before the first arrival time, never a capture-clock pin.
    for path in re.split(r'(?m)^\s*Endpoint:\s*', text)[1:]:
        slack = re.search(rf'({NUM})\s+slack\s+\(VIOLATED\)', path)
        if slack:
            endpoint = path.split()[0]
            data = path.split('data arrival time')[0]
            points = re.findall(r'(?m)(\S+/\S+)\s*(?:\(sky130_\w+\))?\s*$', data)
            if '/' not in endpoint:
                if points and points[-1].startswith(endpoint + '/'):
                    endpoint = points[-1]
                elif 'output port' not in path.split('Path Group:')[0]:
                    raise ValueError(f'no data pin for hold endpoint {endpoint}')
            yield canonical(endpoint), float(slack[1])


def inventory(sta, netlist):
    pins, masters, drivers, loads, clocks = index(netlist)
    nets, hold = {}, {}

    def clock(net):
        return net in clocks or net.startswith(('clknet_', 'clk_regs')) or any(
            '__clkbuf_' in d['master'] for d in drivers[net])

    for corner in CORNERS:
        directory = sta / f'{corner}_tt_025C_1v80'
        kind = None
        checks = (directory / 'checks.rpt').read_text()
        if 'report_check_types' not in checks and not any(k in checks for k in KINDS):
            raise ValueError(f'no electrical checks in {directory}')
        for line in checks.splitlines():
            line = line.strip()
            if line in KINDS:
                kind = KINDS[line]
            elif line.startswith('====='):
                kind = None
            elif kind and '(VIOLATED)' in line:
                match = ROW.fullmatch(line)
                if not match:
                    raise ValueError(line)
                pin, limit, actual, slack = match.groups()
                pin = canonical(pin)
                net = pins[pin] if '/' in pin else pin
                r = nets.setdefault(net, dict(net=net, drivers=drivers[net], loads=loads[net],
                    sinks=len(loads[net]), sig_type='CLOCK' if clock(net) else 'SIGNAL',
                    worst={}, worst_actual={}, pins=0, sample=pin))
                r['pins'] += 1
                r['worst'][kind] = min(r['worst'].get(kind, 0), float(slack))
                r['worst_actual'][kind] = max(r['worst_actual'].get(kind, 0), float(actual))
                if kind == 'slew':
                    r['slew_ratio'] = max(r.get('slew_ratio', 0), float(actual) / float(limit))

        report = (directory / 'min.rpt').read_text()
        paths = list(min_paths(report))
        if report.count('slack (VIOLATED)') != len(paths):
            raise ValueError(f'unparsed hold path in {directory}')
        # H1's violator list can include paths beyond the report_checks limit.
        extra = directory / 'violator_list.rpt'
        if extra.exists():
            for pin, slack in re.findall(rf'\[hold [^\]]+\]\s+\S+ -> (\S+) : ({NUM})', extra.read_text()):
                paths.append((canonical(pin), float(slack)))
        for pin, slack in paths:
            inst = pin.rpartition('/')[0]
            net = pins.get(pin)
            if '/' in pin and net is None:
                raise ValueError(f'unmapped hold pin {pin}')
            h = hold.setdefault(pin, dict(endpoint=pin, master=masters.get(inst), net=net,
                clock=clock(net) if net else False, slack={}))
            h['slack'][corner] = min(h['slack'].get(corner, 0), slack)
    return dict(nets=list(nets.values()), hold=list(hold.values()))


if __name__ == '__main__':
    sta, nl, output = map(Path, sys.argv[1:])
    result = inventory(sta, nl.read_text())
    with output.open('x') as f:
        json.dump(result, f, indent=2)
    print('RC_INVENTORY', len(result['nets']), 'nets', len(result['hold']), 'hold endpoints')
