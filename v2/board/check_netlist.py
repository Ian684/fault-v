"""Offline check for the flat, zero-rotation, single-stub P7 schematic."""
import ast
import csv
import re
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def parse(path):
    stack = [[]]
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', path.read_text(encoding='utf-8-sig')):
        if token == '(':
            stack.append([])
        elif token == ')':
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(ast.literal_eval(token) if token.startswith('"') else token)
    require(len(stack) == len(stack[0]) == 1, path)
    return stack[0][0]


def children(node, key):
    return [c for c in node if isinstance(c, list) and c[0] == key]


def one(node, key):
    items = children(node, key)
    require(len(items) == 1, (node[0], key))
    return items[0]


def point(node):
    return tuple(map(Decimal, node[1:3]))


def extract():
    sch = parse(BASE/'kicad/fv2_bringup.kicad_sch')
    local = parse(BASE/'kicad/lib/fv2.kicad_sym')
    lib = {'fv2:'+s[1]: s[2:] for s in children(local, 'symbol')}
    require(lib == {s[1]: s[2:] for s in children(one(sch,'lib_symbols'),'symbol')}, 'library cache')
    labels, wires, refs, names = {}, {}, {}, {}
    for label in children(sch,'label'):
        pos = point(one(label,'at'))
        require(pos not in labels, pos)
        labels[pos] = label[1]
    for wire in children(sch,'wire'):
        a,b = map(point, children(one(wire,'pts'),'xy'))
        if b in labels:
            a,b = b,a
        require(a in labels and b not in wires and b == (a[0]+Decimal('5.08'),a[1]), (a,b))
        wires[b] = labels.pop(a)
    require(not labels, labels)
    with (BASE/'BOM.csv').open(encoding='utf-8-sig') as f:
        bom = list(csv.reader(f))[1:]
    inventory = Counter(tuple(row[:3]) for row in bom)
    for sym in children(sch,'symbol'):
        props = {p[1]:p[2] for p in children(sym,'property')}
        ref = props['Reference']
        require(ref not in refs and props['Footprint'], ref)
        inventory[ref,props['Value'],props['Footprint']] -= 1
        origin = one(sym,'at')
        require(origin[3]=='0' and not children(sym,'mirror'),ref)
        definition = lib[one(sym,'lib_id')[1]]
        pins = [p for unit in children(definition,'symbol') for p in children(unit,'pin')]
        require(Counter(p[1] for p in children(sym,'pin')) ==
                Counter(one(p,'number')[1] for p in pins),ref)
        refs[ref] = []
        names[ref] = []
        for n,pin in enumerate(sorted(pins,key=lambda p:int(one(p,'number')[1])),1):
            require(one(pin,'number')[1]==str(n),ref)
            dx,dy = point(one(pin,'at'))
            x,y = point(origin)
            pos = x+dx,y-dy
            require(pos in wires, f'open {ref}.{n} at {pos}')
            refs[ref].append(wires.pop(pos))
            names[ref].append(one(pin,'name')[1])
    require(not wires and not any(inventory.values()), (wires,inventory.most_common(2)))
    return refs,names


def check():
    nets,names = extract()

    def expect(ref,*expected):
        require(nets[ref] == list(expected), (ref,nets[ref],expected))

    signals = ['reserved']*5+['unused','mgmt_uart_tx','unused','uart_rx','uart_tx',
               'gpio_in[0]','gpio_in[1]',*[f'gpio_out[{i}]' for i in range(4)],
               'running','boot_error']+['unused']*20
    expected = {f'mprj_io[{i}]':s for i,s in enumerate(signals)}
    expected.update(wb_clk_i='clk',wb_rst_i='reset_active_high')
    with (BASE.parent/'asic/h2c/pinmap.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    require(len(rows)==40 and {r['port']:r['signal'] for r in rows}==expected,'pin map changed')
    g = 'GND'
    rails = 'VCCD1 VCCD2 VCCD VDDA1 VDDA2 VDDA VDDIO'.split()
    returns = 'VSSD1 VSSD2 VSSD VSSA1 VSSA2 VSSA VSSIO'.split()
    extra = 'CLK_IN RESET_N CS_N SCK MOSI MISO READY USER_CLK2'.split()
    pads = [f'IO{i:02}' for i in range(38)]
    require(names['U1']==list(expected)[:38]+rails+returns+extra,'adapter pin names')
    expect('U1',*pads,*rails,*([g]*7),*extra)
    access = defaultdict(set)
    for ref,connections in nets.items():
        if ref.startswith(('J','TP')):
            for net in connections:
                access[net].add(ref)
    for i,(start,end) in enumerate([(0,8),(8,18),(18,28),(28,38)],1):
        expect(f'J{i}',g,*pads[start:end],g)
    for net in pads+extra+rails:
        require(access[net], 'no access '+net)
    expect('J5','AUX3V3',g)
    for i,rail in enumerate(rails):
        src,reg,hi,out = [p+rail for p in ['VIN_','REG_','HI_','I_']]
        expect(f'J{6+i*3}',src,g)
        expect(f'U{2+i*2}',g,reg,src)
        expect(f'J{7+i*3}',reg,hi,g)
        expect(f'R{i+1}',hi,rail)
        expect(f'U{3+i*2}',out,g,hi,rail,'AUX3V3')
        expect(f'J{8+i*3}',g,hi,rail,out,g)
    expect('J27','HOST_TX','IO09',g)
    expect('J28','MG_TX','IO06',g)
    expect('J29','HOST_TX','IO08','IO06')
    expect('J30','MG_TX','IO05')
    expect('Y1','AUX3V3',g,'XO_OUT','AUX3V3')
    expect('J31','SMA_IN',g)
    expect('J32','XO_OUT','CLK_SRC','SMA_IN')
    expect('R11','CLK_SRC','CLK_IN')
    for ref in ['SW1','J33']:
        expect(ref,'RESET_N',g)
    expect('U16','RESET_N','VDDIO',g)
    expect('U17','CS_N','MISO','WP_N',g,'MOSI','SCK','HOLD_N','VDDIO')
    expect('J34',g,'CS_N','SCK','MOSI','MISO','VDDIO')
    clamps = {v[0] for k,v in nets.items() if k.startswith('D') and v[1]==g}
    require(set(access)-{g} <= clamps, set(access)-{g}-clamps)
    print(f'PASS {len(nets)} symbols, {sum(map(len,nets.values()))} pins, library/BOM, '
          '38 pads, 7 supply paths and returns, peripheral feeds, connector clamps')
    print('wb_clk_i / wb_rst_i checked at CLK_IN / RESET_N proxies only. Bonds unverified.')


if __name__ == '__main__':
    check()
