"""G9 H2: reviewed signoff SDC + timing_extra.tcl for a given H2 netlist, by the H1 rules (W24 week25_signoff):
- the reset_n false path ends only at the asynchronous SET_B pins of the reset synchronizer flops (H1: 3 pins);
- each asynchronous input (uart_rx, gpio_in[0], gpio_in[1]) is false-pathed only to its first sampling flop's D pin;
- timing_extra reports the synchronizer flop-to-flop paths and the pulse/period checks, as H1 did.
H1 named these endpoints by hand. Here they are found structurally and the script fails unless each is unique.
H2 synthesis folds the loader's reset gating into the first stage. The walk allows single-fanout hops
through parsed cells with one output and rejects continuous assignments on any net it visits.
Usage: python3 gen_signoff_sdc.py <netlist.v> <out_dir>
"""
import os, re, sys, json
from pathlib import Path
PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'
h2c = TOP == 'fault_v_h2c_top'
net_path, out = Path(sys.argv[1]), Path(sys.argv[2])
text = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', net_path.read_text(), flags=re.S)
cells = []
for m in re.finditer(r'\n\s*(sky130_fd_sc_hd__\w+)\s+(\S+)\s*\((.*?)\);', text, re.S):
    pins = {k: v.strip() for k, v in re.findall(r'\.(\w+)\(\s*([^()]*?)\s*\)', m.group(3))}
    cells.append((m.group(1), m.group(2), pins))
OUTS = {'X', 'Y', 'Q', 'Q_N'}
loads = {}
for ref, name, pins in cells:
    if '__diode_' in ref:   # antenna diodes (one DIODE pin, no output) are not logic loads
        continue
    for p, n in pins.items():
        if p not in OUTS and p not in ('VPWR', 'VGND', 'VPB', 'VNB'):
            loads.setdefault(n, []).append((ref, name, p))
drv_out = {name: pins for ref, name, pins in cells}

# An assign can hide a load from the cell-pin index, so reject it on a walked net.
assigned_nets = {}
for statement in re.findall(r'\bassign\s+([^;]+);', text):
    for token in re.findall(r'\\\S+|[a-zA-Z_$][\w$]*(?:\s*\[\s*\d+\s*\])?', statement):
        assigned_nets[re.sub(r'\s+', '', token.lstrip('\\'))] = statement.strip()

def checked_loads(net):
    key = re.sub(r'\s+', '', net.lstrip('\\'))
    statement = assigned_nets.get(key) or assigned_nets.get(key.split('[', 1)[0])
    if statement:
        raise AssertionError(f'Unsupported alias on synchronizer net {net}: assign {statement}')
    return loads.get(net, [])

# single-input non-inverting cells PnR adds (wire buffers, hold delays; h2c_c4j has clkdlybuf4s25_1 input3 on reset_n)
HOP = re.compile(r'__((clk)?buf_\d+|clkdlybuf\w+|dlygate\w+|dlymetal\w+)$')
# Post-PnR netlists put input buffers after the port (e.g. input3: buf_2 A=reset_n X=net3): follow single-fanout buffers.
rnet = 'reset_n'
reset_nets = set()
while True:
    if rnet in reset_nets:
        raise AssertionError(f'Reset buffer cycle at {rnet}')
    reset_nets.add(rnet)
    ls = checked_loads(rnet)
    if all('__df' in ref and pin == 'SET_B' for ref, _, pin in ls):
        break
    # buf_* and clkbuf_* are both single-input non-inverting buffers (k5r's repair put clkbuf_4 wire9202 on the reset net)
    if not (len(ls) == 1 and HOP.search(ls[0][0]) and ls[0][2] == 'A'):
        raise AssertionError(f'Reset assertion net {rnet} has unexpected loads: {ls}')
    rnet = drv_out[ls[0][1]]['X']
reset = [(name, pins) for ref, name, pins in cells if pins.get('SET_B') == rnet and '__df' in ref]
assert len(reset) == 3, reset
# order the reset pipe by its D chain
qs = {pins['Q']: name for name, pins in reset}
if len(qs) != len(reset):
    raise AssertionError(f'Reset synchronizer flops share Q nets: {reset}')
reset_names = {name for name, _ in reset}
def next_stage(name):
    """From a reset flop's Q, follow single-load buffer/hold-delay hops to the next reset flop's D (None at the end)."""
    net = dict(reset)[name]['Q']
    for _ in range(8):
        ls = checked_loads(net)
        stages = [n for _, n, pin in ls if n in reset_names and pin == 'D']
        if stages:
            if len(ls) != 1:
                raise AssertionError(f'Reset synchronizer fork at {name}/Q ({net}): {ls}')
            return stages[0]
        if len(ls) != 1 or not HOP.search(ls[0][0]) or ls[0][2] != 'A':
            return None
        net = drv_out[ls[0][1]]['X']
    raise AssertionError(f'Reset synchronizer path from {name} too long')
succ = {name: next_stage(name) for name, _ in reset}
first = [name for name, _ in reset if name not in succ.values()]; assert len(first) == 1, (first, succ)
chain = first
while succ[chain[-1]]:
    if succ[chain[-1]] in chain:
        raise AssertionError(f'Reset synchronizer cycle: {chain} -> {succ[chain[-1]]}')
    chain.append(succ[chain[-1]])
assert len(chain) == 3, chain
def first_flop(port):
    net, hops = port, []
    for _ in range(16):  # post-PnR: input buffer, hold delay cells, wire buffers (k5r: up to 11), folded reset gate, buffer
        ls = checked_loads(net)
        assert len(ls) == 1, (port, net, ls)
        ref, name, pin = ls[0]
        if '__df' in ref:
            assert pin == 'D', (port, ref, pin); return name, hops
        hops.append((ref, name))
        outs = [v for k, v in drv_out[name].items() if k in OUTS]; assert len(outs) == 1
        net = outs[0]
    raise AssertionError(('no flop within 16 stages', port))
def second_flop(f):
    # the synchronizer's second stage: the first flop's Q reaches exactly one flop D, possibly through the same kind of
    # folded reset gate (single-fanout combinational stages only)
    return first_flop(drv_out[f]['Q'])[0]
def uart_flops(net, hops=()):
    # H2C shares RX between the boot loader and firmware UART. Follow both
    # branches, including any common input buffers, up to their first D pins.
    assert len(hops) < 16, (net, hops)
    loads_here = checked_loads(net)
    assert 1 <= len(loads_here) <= 2, (net, loads_here)
    for ref, name, pin in loads_here:
        if '__df' in ref:
            assert pin == 'D', (net, ref, pin)
            yield name, hops
        else:
            output, = (v for k, v in drv_out[name].items() if k in OUTS)
            yield from uart_flops(output, (*hops, (ref, name)))

ports = {}
sources = {}
endpoints = {name: f'reset stage {i}' for i, name in enumerate(chain, 1)}
def add_chain(p, source, f, hops):
    sources[p] = source
    ports[p] = dict(first=f, second=second_flop(f), path=hops)
    for stage in ('first', 'second'):
        name = ports[p][stage]
        endpoint = f'{p} {stage} stage'
        if name in endpoints:
            raise AssertionError(f'Shared synchronizer endpoint {name}: {endpoints[name]} and {endpoint}')
        endpoints[name] = endpoint

base = Path(__file__).parent.parent / 'constraints.sdc'
if h2c:
    base = Path(__file__).parents[2] / 'h2c/synth/constraints.sdc'
    receivers = list(uart_flops('uart_rx'))
    assert len(receivers) == 2, receivers
    for i, receiver in enumerate(receivers):
        add_chain(f'uart_rx_{i}', 'uart_rx', *receiver)
else:
    add_chain('uart_rx', 'uart_rx', *first_flop('uart_rx'))
for p in ('gpio_in[0]', 'gpio_in[1]'):
    add_chain(p, p, *first_flop(p))

sdc = base.read_text().replace('set_false_path -from [get_ports reset_n]\n', '').replace(
    '# External reset assertion is asynchronous; release is synchronized internally.\n', '')
assert 'set_false_path' not in sdc
sdc += f'''# External reset assertion is asynchronous; release is synchronized internally.
# Exception limited to the three asynchronous reset synchronizer controls (found structurally by gen_signoff_sdc.py).
set reset_targets [get_pins {{{' '.join(n + '/SET_B' for n in chain)}}}]
if {{[llength $reset_targets] != 3}} {{error "Reset endpoint mismatch"}}
set_false_path -from [get_ports reset_n] -to $reset_targets
# External asynchronous inputs terminate only at their first sampling FF.
foreach {{port pin}} {{{' '.join(('{' + p + '}' if '[' in p else sources[p]) + ' ' + v['first'] + '/D' for p, v in ports.items())}}} {{
    set src [get_ports $port]
    set dst [get_pins $pin]
    if {{[llength $src] != 1 || [llength $dst] != 1}} {{error "CDC endpoint mismatch"}}
    set_false_path -from $src -to $dst
}}
'''
if h2c:
    # Wishbone budgets of the Caravel template (efabless caravel_user_project, openlane/user_project_wrapper/
    # base_user_project_wrapper.sdc, read 2026-12-22): port, delay max/min, transition max/min.
    # The template's 2-cycle paths through cyc/stb/ack are not used, so these paths are timed in one cycle.
    wb_in = [('wbs_cyc_i', 4.74, 1.69, 0.17, 0.09), ('wbs_stb_i', 4.13, 1.86, 0.15, 0.15), ('wbs_we_i', 3.74, 1.65, 0.14, 0.09),
             ('wbs_sel_i[*]', 3.17, 1.19, 0.18, 0.09), ('wbs_adr_i[*]', 3.89, 0.79, 0.92, 0.07),
             ('wbs_dat_i[*]', 4.61, 1.04, 0.84, 0.07)]
    for port, dmax, dmin, tmax, tmin in wb_in:
        sdc += (f'set_input_delay -max {dmax} -clock core_clk [get_ports {{{port}}}]\n'
                f'set_input_delay -min {dmin} -clock core_clk [get_ports {{{port}}}]\n'
                f'set_input_transition -max {tmax} [get_ports {{{port}}}]\nset_input_transition -min {tmin} [get_ports {{{port}}}]\n')
    for port, dmax, dmin in [('wbs_ack_o', 8.41, 1.37), ('wbs_dat_o[*]', 3.62, 1.13)]:
        # never looser than the 4.0 / 0.5 ns the layout was built with; a smaller min output delay is the stricter hold check
        sdc += (f'set_output_delay -max {max(dmax, 4.0)} -clock core_clk [get_ports {{{port}}}]\n'
                f'set_output_delay -min {min(dmin, 0.5)} -clock core_clk [get_ports {{{port}}}]\nset_load 0.19 [get_ports {{{port}}}]\n')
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
