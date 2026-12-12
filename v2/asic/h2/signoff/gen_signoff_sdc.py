"""G9 H2: reviewed signoff SDC + timing_extra.tcl for a given H2 netlist, by the H1 rules (W24 week25_signoff):
- the reset_n false path ends only at the asynchronous SET_B pins of the reset synchronizer flops (H1: 3 pins);
- each asynchronous input (uart_rx, gpio_in[0], gpio_in[1]) is false-pathed only to its first sampling flop's D pin;
- timing_extra reports the synchronizer flop-to-flop paths and the pulse/period checks, as H1 did.
H1 named these endpoints by hand. Here they are found structurally and the script fails unless each is unique:
in H2 synthesis folds the loader's reset gating into the first stage, so an input reaches its first flop through
exactly one 2-input gate + buffer (checked: the path must be purely combinational, single fanout, no other flop).
Usage: python3 gen_signoff_sdc.py <netlist.v> <out_dir>
"""
import re, sys, json
from pathlib import Path
net_path, out = Path(sys.argv[1]), Path(sys.argv[2])
text = net_path.read_text()
cells = []
for m in re.finditer(r'\n\s*(sky130_fd_sc_hd__\w+)\s+(\S+)\s*\((.*?)\);', text, re.S):
    pins = {k: v.strip() for k, v in re.findall(r'\.(\w+)\(\s*([^()]*?)\s*\)', m.group(3))}
    cells.append((m.group(1), m.group(2), pins))
OUTS = {'X', 'Y', 'Q', 'Q_N'}
loads = {}
for ref, name, pins in cells:
    for p, n in pins.items():
        if p not in OUTS and p not in ('VPWR', 'VGND', 'VPB', 'VNB'):
            loads.setdefault(n, []).append((ref, name, p))
drv_out = {name: pins for ref, name, pins in cells}
# Post-PnR netlists put input buffers after the port (e.g. input3: buf_2 A=reset_n X=net3): follow single-fanout buffers.
rnet = 'reset_n'
while True:
    ls = [l for l in loads.get(rnet, []) if '__df' not in l[0]]
    if not ls:
        break
    assert len(ls) == 1 and '__buf_' in ls[0][0] and ls[0][2] == 'A', ('reset_n fans out beyond one buffer', rnet, ls)
    rnet = drv_out[ls[0][1]]['X']
reset = [(name, pins) for ref, name, pins in cells if pins.get('SET_B') == rnet and '__df' in ref]
assert len(reset) == 3, reset
# order the reset pipe by its D chain
qs = {pins['Q']: name for name, pins in reset}
first = [name for name, pins in reset if pins['D'] not in qs]; assert len(first) == 1
chain = first
while True:
    q = dict(reset)[chain[-1]]['Q']; nxt = [n for n, p in reset if p['D'] == q]
    if not nxt: break
    chain += nxt
assert len(chain) == 3, chain
def first_flop(port):
    net, hops = port, []
    for _ in range(8):   # post-PnR: input buffer + hold delay cells + folded reset gate + buffer
        ls = [l for l in loads.get(net, [])]
        assert len(ls) == 1, (port, net, ls)
        ref, name, pin = ls[0]
        if '__df' in ref:
            assert pin == 'D', (port, ref, pin); return name, hops
        hops.append((ref, name))
        outs = [v for k, v in drv_out[name].items() if k in OUTS]; assert len(outs) == 1
        net = outs[0]
    raise AssertionError(('no flop within 8 stages', port))
def second_flop(f):
    # the synchronizer's second stage: the first flop's Q reaches exactly one flop D, possibly through the same kind of
    # folded reset gate (single-fanout combinational stages only)
    return first_flop(drv_out[f]['Q'])[0]
ports = {}
for p in ('uart_rx', 'gpio_in[0]', 'gpio_in[1]'):
    f, hops = first_flop(p); ports[p] = dict(first=f, second=second_flop(f), path=hops)
sdc = (Path(__file__).parent.parent / 'constraints.sdc').read_text().replace('set_false_path -from [get_ports reset_n]\n', '').replace(
    '# External reset assertion is asynchronous; release is synchronized internally.\n', '')
assert 'set_false_path' not in sdc
sdc += f'''# External reset assertion is asynchronous; release is synchronized internally.
# Exception limited to the three asynchronous reset synchronizer controls (found structurally by gen_signoff_sdc.py).
set reset_targets [get_pins {{{' '.join(n + '/SET_B' for n in chain)}}}]
if {{[llength $reset_targets] != 3}} {{error "Reset endpoint mismatch"}}
set_false_path -from [get_ports reset_n] -to $reset_targets
# External asynchronous inputs terminate only at their first sampling FF.
foreach {{port pin}} {{{' '.join(('{' + p + '}' if '[' in p else p) + ' ' + v['first'] + '/D' for p, v in ports.items())}}} {{
    set src [get_ports $port]
    set dst [get_pins $pin]
    if {{[llength $src] != 1 || [llength $dst] != 1}} {{error "CDC endpoint mismatch"}}
    set_false_path -from $src -to $dst
}}
'''
pairs = [chain[0], chain[1], chain[1], chain[2]] + [x for v in ports.values() for x in (v['first'], v['second'])]
extra = f'''source /work/h1ref/propagate_clock.tcl
puts "FAULTV_SYNCHRONIZER_PATHS_CURRENT_CORNER"
foreach {{a z}} {{{' '.join(pairs)}}} {{
    report_checks -from [get_pins $a/Q] -to [get_pins $z/D] -path_delay min_max -format full_clock_expanded -digits 6
}}
puts "FAULTV_PULSE_PERIOD_CHECKS"
report_check_types -min_pulse_width -min_period -violators -digits 6
puts "FAULTV_REVIEWED_TIMING_COMPLETED"
'''
out.mkdir(parents=True, exist_ok=True)
(out / 'constraints_reviewed.sdc').write_text(sdc); (out / 'timing_extra.tcl').write_text(extra)
(out / 'endpoints.json').write_text(json.dumps({'reset_chain': chain, 'inputs': ports}, indent=2))
print(json.dumps({'reset_chain': chain, 'inputs': {k: (v['first'], v['second'], v['path']) for k, v in ports.items()}}))
