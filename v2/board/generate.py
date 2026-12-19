"""Rebuild KiCad 8 draft and BOM. Overwrites generated files."""
import csv
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

base = Path(__file__).resolve().parent
project = 'fv2_bringup'
folder = base / 'kicad'
parts = {}
library = {}
body = []
g = 'GND'
aux = 'AUX3V3'
io = 'VDDIO'
rails = 'VCCD1 VCCD2 VCCD VDDA1 VDDA2 VDDA VDDIO'.split()
pads = [f'IO{i:02}' for i in range(38)]
spi = 'CS_N SCK MOSI MISO'.split()
sot = 'Package_TO_SOT_SMD:SOT-23'
counts = {}

def header(n, rows=1):
    return f'Connector_PinHeader_2.54mm:PinHeader_{rows}x{n//rows:02}_P2.54mm_Vertical'

def part(prefix, kind, value, footprint, purpose, example, nets, pins=None):
    counts[prefix] = counts.get(prefix, 0) + 1
    ref = prefix + str(counts[prefix])
    pins = pins or [str(i+1) for i in range(len(nets))]
    assert len(nets) == len(pins)
    parts[ref] = (kind, value, footprint, purpose, example, nets, pins)

def jack(name, nets, purpose, example='2.54 mm straight header'):
    part('J', 'Port'+str(len(nets)), name, header(len(nets)), purpose, example, nets)

def resistor(a, b, value, purpose):
    part('R','R',value,'Resistor_SMD:R_0805_2012Metric',purpose,
         '0805 precision metal film' if value != '0R1' else '0805 low TCR shunt 0.1%',[a,b])

def cap(net, value='100n'):
    part('C','C',value,'Capacitor_SMD:C_0805_2012Metric','Bypass '+net,'X7R 16V',[net,g])

def protect(net, power=False):
    part('D','TVS','5V TVS' if power else 'ESD','Diode_SMD:D_SOD-323',
         'Clamp '+net,'Nexperia PESD5V0S1BA (SOD323, bidirectional)' if power else 'Nexperia PESD3V3U1UA,115 (SOD323, 3.3 V, 2.6 pF)',[net,g],['K','A'])

def tp(net):
    part('TP','Probe',net,'TestPoint:TestPoint_Pad_D1.5mm','Probe '+net,'bare copper pad',[net])

def circuit():
    returns = 'VSSD1 VSSD2 VSSD VSSA1 VSSA2 VSSA VSSIO'.split()
    extra = ['CLK_IN','RESET_N',*spi,'READY','USER_CLK2']
    part('U','Adapter','H2C DRAFT',header(60,2),'Proposed carrier boundary only',
         'Custom Caravel adapter',pads+rails+[g]*7+extra,
         [f'mprj_io[{i}]' for i in range(38)]+rails+returns+extra)
    for start,end in [(0,8),(8,18),(18,28),(28,38)]:
        jack('PAD'+str(start),[g,*pads[start:end],g],'Passive debug / logic analyzer')
    for net in pads+extra:
        protect(net)
    for net in extra+['IO08','IO09','IO16','IO17',g]:
        tp(net)
    jack('AUX',[aux,g],'External regulated monitor and peripheral supply')
    protect(aux)
    for rail in rails:
        src, reg, pre, read = [p+rail for p in ('VIN_','REG_','HI_','I_')]
        jack('IN_'+rail,[src,g],'Independent limited 5V feed')
        protect(src,True)
        cap(src,'4u7')
        part('U','LDO','1V8' if rail.startswith('VCCD') else '3V3',sot,
             'Local supply '+rail,'MCP1700T-1802E/TT' if rail.startswith('VCCD') else 'MCP1700T-3302E/TT',[g,reg,src],['GND','OUT','IN'])
        cap(reg,'4u7')
        jack('FEED_'+rail,[reg,pre,g],'1-2 local or 2-3 external adjustable PSU (+ then return)')
        protect(reg)
        protect(pre)
        resistor(pre,rail,'0R1','Kelvin sense '+rail)
        part('U','Sense','50V/V',sot+'-5','Current '+rail,'INA180A2IDBVR',
             [read,g,pre,rail,aux],['OUT','GND','IN+','IN-','VS'])
        cap(aux)
        cap(rail)
        cap(rail,'4u7')
        jack('LOG_'+rail,[g,pre,rail,read,g],'Kelvin pair and analog output')
        protect(rail)
        protect(read)
        tp(rail)
        tp(read)
    jack('BOOT_USB',['HOST_TX','IO09',g],'USB UART A TX RX GND','3V3 USB TTL cable')
    jack('MGMT_USB',['MG_TX','IO06',g],'USB UART B TX RX GND','3V3 USB TTL cable')
    jack('BOOT_SEL',['HOST_TX','IO08','IO06'],'One shunt only')
    jack('RX_OPT',['MG_TX','IO05'],'Normally open tentative management RX')
    for net in ['HOST_TX','MG_TX']:
        protect(net)
    resistor('IO08',io,'47k','Idle high')
    for net in ['IO10','IO11']:
        resistor(net,g,'47k','Default low')
    part('Y','XO','25MHz','Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm',
         'Clock source','Abracon ASE-25.000MHZ-LC-T',[aux,g,'XO_OUT',aux],['OE','GND','OUT','VDD'])
    cap(aux)
    part('J','Coax','EXT_CLK','Connector_Coaxial:SMA_Amphenol_132134_Vertical',
         'External sweep clock','Amphenol RF 132134',['SMA_IN',g],['SIG','SHIELD'])
    jack('CLK_SEL',['XO_OUT','CLK_SRC','SMA_IN'],'One shunt only')
    protect('SMA_IN')
    protect('XO_OUT')
    protect('CLK_SRC')
    resistor('CLK_SRC','CLK_IN','33R','Source damping')
    part('SW','Push','RESET','Button_Switch_THT:SW_PUSH_6mm','Manual reset',
         'NO momentary',['RESET_N',g])
    resistor('RESET_N',io,'10k','Reset pull-up')
    jack('HOLD',['RESET_N',g],'Reset hold shunt or external open drain sequencer')
    part('U','Supervisor','OD RESET',sot,'IO brownout','MCP120T-300I/TT (trip 2.85-3.0 V)',
         ['RESET_N',io,g],['RESET_N','VDD','GND'])
    cap(io)
    part('U','Flash','SPI NOR','Package_SO:SOIC-8_5.3x5.3mm_P1.27mm',
         'Management boot','Winbond W25Q32RVCSJM',
         ['CS_N','MISO','WP_N',g,'MOSI','SCK','HOLD_N',io],
         ['CS_N','DO','WP_N','GND','DI','CLK','HOLD_N','VCC'])
    for net in ['CS_N','WP_N','HOLD_N']:
        resistor(net,io,'10k','SPI idle / single mode')
    cap(io)
    jack('FLASH',[g,*spi,io],'Passive SPI probe / programming only with bus released')

def uid(key):
    return str(uuid5(NAMESPACE_URL,project+'/'+key))

def prop(name,value,x,y,hidden=False):
    hide = '(hide yes)' if hidden else ''
    return f'(property "{name}" "{value}" (at {x:g} {y:g} 0) (effects (font (size 1.27 1.27)) {hide}))'

def definition(kind,prefix,value,fp,pins):
    fields = prop('Reference',prefix,0,5)+prop('Value',value,0,2.54)+prop('Footprint',fp,0,0,True)
    h = len(pins)*2.54
    lines = [f'(pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes) {fields}',
             f'(symbol "{kind}_0_1" (rectangle (start -15.24 1.27) (end 15.24 {-h+1.27:g}) (stroke (width 0.254) (type default)) (fill (type background))))',
             f'(symbol "{kind}_1_1"']
    for i,name in enumerate(pins):
        typ = {
            'LDO': ['passive','power_out','input'],
            'Sense': ['output','passive','input','input','input'],
            'Flash': ['input','tri_state','input','passive','input','input','input','input'],
            'XO': ['input','passive','output','input'],
            'Supervisor': ['open_collector','input','passive'],
        }.get(kind, ['passive']*len(pins))[i]
        lines.append(f'(pin {typ} line (at -20.32 {-i*2.54:g} 0) (length 5.08) (name "{name}" (effects (font (size 1.27 1.27)))) (number "{i+1}" (effects (font (size 1 1)))))')
    return '\n'.join(lines)+')'

def render():
    root = uid('sheet')
    x,y = 76.2,25.4
    rows = [['reference','value','footprint','function','generic example']]
    for ref,(kind,value,fp,purpose,example,nets,pins) in parts.items():
        prefix = ref.rstrip('0123456789')
        library.setdefault(kind,definition(kind,prefix,value,fp,pins))
        rows.append([ref,value,fp,purpose,example])
        if y+len(nets)*2.54>790:
            x,y = x+101.6,25.4
        assert x < 1140
        fields = prop('Reference',ref,x,y-6.35)+prop('Value',value,x,y-3.81)+prop('Footprint',fp,x,y,True)
        ids = ''.join(f'(pin "{i+1}" (uuid {uid(ref+":"+str(i))}))' for i in range(len(nets)))
        body.append(f'''(symbol (lib_id "fv2:{kind}") (at {x:g} {y:g} 0) (unit 1)
          (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {uid(ref)})
          {fields} {ids}
          (instances (project "{project}" (path "/{root}" (reference "{ref}") (unit 1)))))''')
        for i,net in enumerate(nets):
            p = f'{x-25.4:g} {y+i*2.54:g}'
            body.append(f'(wire (pts (xy {p}) (xy {x-20.32:g} {y+i*2.54:g})) (stroke (width 0) (type default)) (uuid {uid("w"+p)}))')
            body.append(f'(label "{net}" (at {p} 180) (effects (font (size 1.27 1.27)) (justify right bottom)) (uuid {uid("l"+p)}))')
        y += 12.7+len(nets)*2.54
    def symbols(prefix):
        return '\n'.join(f'(symbol "{prefix}{k}" {v})' for k,v in library.items())
    def save(path,data):
        (folder/path).write_text(data+'\n',encoding='utf-8')
    save('lib/fv2.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "fv2")\n'+symbols('')+')')
    save('sym-lib-table','(sym_lib_table (version 7) (lib (name "fv2")(type "KiCad")(uri "${KIPRJMOD}/lib/fv2.kicad_sym")(options "")(descr "P7 draft")))')
    save(project+'.kicad_pro',json.dumps({'meta':{'filename':project+'.kicad_pro','version':1},'sheets':[[root,'Root']]},indent=2))
    save(project+'.kicad_sch',f'''(kicad_sch (version 20231120) (generator "fv2")
      (uuid {root}) (paper "A0")
      (title_block (title "Fault-V H2C | P7 DRAFT | THEORETICAL | Adapter pin numbers only") (rev "0"))
      (lib_symbols {symbols("fv2:")})
      '''+'\n'.join(body)+'\n(sheet_instances (path "/" (page "1"))))')
    with (base/'BOM.csv').open('w',newline='',encoding='utf-8') as out:
        csv.writer(out,lineterminator='\n').writerows(rows)

if __name__ == '__main__':
    circuit()
    render()
