"""Build one ROM, selected by PS AXI GPIO; all four cases share model weights."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; WORK=HERE/'cnn_build'; STAGE='history/16_extension_b_int8_apps'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(path,old,new):
    text=path.read_text(); assert text.count(old)==1,(path,old); path.write_text(text.replace(old,new))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=HERE.parent.parent);a=ap.parse_args();src=(a.repo/STAGE).resolve()
    if WORK.exists():raise SystemExit('cnn_build exists; rename before retrying')
    sys.path.insert(0,str(src))
    from application_models import input_image,outputs,convolution,dense,control
    from application_asm import Asm,kernel,words,assembly,BASE
    from protocol import decode_packet
    model=json.loads((HERE/'model.json').read_text(encoding='utf-8'))
    # Extend only a local copy of the interpreter with GPIO input semantics.
    code=(src/'binary_model.py').read_text(); old='def run(words,initial,end_pc=None):';assert code.count(old)==1;code=code.replace(old,'def run(words,initial,end_pc=None,gpio=0):')
    old='elif address in [0x20000000,0x20000100,0x20000104,0x20000200] and size==4:';assert code.count(old)==1;code=code.replace(old,'elif address==0x20000204 and size==4 and not isstore:\n    value=gpio;write=True\n   '+old)
    ns={};exec(compile(code,str(src/'binary_model.py'),'exec'),ns);run=ns['run']
    p=Asm(); p.li(21,BASE);p.li(18,0x20000204);p.emit('lw',17,18,0);p.emit('andi',17,17,3);p.emit('sw',17,21,0x700)
    cases=[];initials=[]
    for e in model['examples']:
        d=dict(app='CHAIN_INT8',name=str(e['id']),input=e['input'],conv_weights=model['conv_weights'],conv_bias=model['conv_bias'],conv_control=[control(*model['conv_scale'])]*3,fc_input=[0]*24,fc_weights=model['fc_weights'],fc_bias=model['fc_bias'],fc_control=[control(*model['fc_scale'])]*4)
        initial=input_image(d);initials.append(initial);raw,f=convolution(d);dr,l,pred=dense(d,f);assert pred==e['id'];cases.append(dict(**e,expected=dict(conv_raw=raw,features=f,dense_raw=dr,logits=l,prediction=pred)))
    def initialize(initial,off,length):
        for i in range(off,off+length,4):p.li(10,int.from_bytes(initial[i:i+4],'little'));p.emit('sw',10,21,i)
    for off,length in [(0x40,0x60),(0x180,0xa0)]:initialize(initials[0],off,length)
    for i in range(3):p.li(10,i);p.emit('beq',17,10,'case'+str(i))
    p.emit('jal',0,'case3')
    for i,initial in enumerate(initials):
        p.label('case'+str(i));initialize(initial,0,20);p.emit('jal',0,'compute')
    p.label('compute');p.append(kernel('CHAIN_INT8',True),'cnn_');p.label('kernel_end');end_pc=len(p.ops)*4
    p.li(21,0x20000100)
    def literal(b):p.li(10,b);p.emit('jal',31,'send_byte')
    for b in b'FVC2':literal(b)
    p.li(18,BASE+0x700);p.emit('lbu',10,18,0);p.emit('jal',31,'send_byte')
    regions=[(0x800,96),(0x1000,24),(0x900,16),(0x1100,4),(0x1110,4)]
    for n,(offset,count) in enumerate(regions):
        p.li(18,BASE+offset);p.li(20,count);p.label('region_'+str(n));p.emit('lbu',10,18,0);p.emit('jal',31,'send_byte');p.emit('addi',18,18,1);p.emit('addi',20,20,-1);p.emit('bne',20,0,'region_'+str(n))
    for b in b'END!':literal(b)
    p.label('drain');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'drain')
    for addr,val in [(0x20000200,5),(0x20000000,1)]:p.li(21,addr);p.li(10,val);p.emit('sw',10,21,0)
    p.emit('ebreak');p.label('send_byte');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'send_byte');p.emit('sw',10,21,0);p.li(12,1200);p.label('pace');p.emit('addi',12,12,-1);p.emit('bne',12,0,'pace');p.emit('jalr',0,31,0)
    encoded=words(p);packets=[]
    for case in cases:
        m=run(encoded,bytearray(16384),end_pc=end_pc,gpio=case['id']);assert m['status']==1 and m['total_custom']==100
        packet=b'FVC2'+bytes([case['id']])+b''.join(m['ram'][off:off+n] for off,n in regions)+b'END!';assert len(packet)==153 and m['uart']==packet
        assert decode_packet(packet,case['id'])==case['expected'];packets.append(packet);print('PASS machine-code case',case['id'],case['label'],case['expected']['logits'])
    WORK.mkdir();(WORK/'programs').mkdir();(WORK/'logs').mkdir();(WORK/'verify').mkdir()
    for folder in ['rtl','board','constraints']:shutil.copytree(src/folder,WORK/folder)
    for name in ['build.tcl','create_project.tcl','ps_preset.tcl','record_fpga_identity.py','known_hosts']:shutil.copy2(src/name,WORK/name)
    # AXI GPIO output bit 0 = run, bits 2:1 = case. Same FCLK domain. No CPU/SoC RTL changes.
    replace(WORK/'create_project.tcl','CONFIG.C_GPIO_WIDTH 1 CONFIG.C_ALL_OUTPUTS','CONFIG.C_GPIO_WIDTH 3 CONFIG.C_ALL_OUTPUTS')
    replace(WORK/'board/fault_v_payload.v','input wire run,btn_reset,','input wire [2:0] run,\n    input wire btn_reset,')
    replace(WORK/'board/fault_v_payload.sv','input wire run,','input wire [2:0] run,')
    replace(WORK/'board/fault_v_payload.sv','|| !run;','|| !run[0];')
    replace(WORK/'board/fault_v_payload.sv','.gpio_in(sw_sync)','.gpio_in(run[2:1])')
    rom=WORK/'programs/applications_demo.mem';rom.write_text(''.join(f'{w:08x}\n' for w in encoded+[0]*(4096-len(encoded))))
    (WORK/'programs/cnn_demo.S').write_text(assembly(p));(WORK/'verify/expected_uart.mem').write_text(''.join(f'{b:02x}\n' for packet in packets for b in packet));shutil.copy2(HERE/'tb_cnn.sv',WORK/'verify/tb_cnn.sv')
    manifest=dict(cases=cases,training=model['training'],packet_bytes=153,rom_sha256=digest(rom),words=len(encoded),custom_instructions=100)
    (WORK/'cnn_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS all four machine-code cases;',len(encoded),'ROM words; 153 bytes each')
if __name__=='__main__':main()
