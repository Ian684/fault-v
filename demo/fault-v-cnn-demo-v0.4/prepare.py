"""Create an isolated Extension B build with a UART-reporting CHAIN_INT8 ROM."""
import argparse, hashlib, json, shutil, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
STAGE='history/16_extension_b_int8_apps'
WORK=HERE/'cnn_build'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--repo',type=Path,default=HERE.parent.parent); a=ap.parse_args()
    src=(a.repo/STAGE).resolve()
    if WORK.exists(): raise SystemExit('cnn_build already exists. Rename it before preparing a fresh build.')
    if not (src/'application_asm.py').is_file(): raise SystemExit('Extension B not found: '+str(src))
    sys.path.insert(0,str(src))
    from application_models import datasets,input_image,outputs,convolution,dense
    from application_asm import Asm,kernel,words,assembly,BASE
    from binary_model import run
    d=next(x for x in datasets() if x['app']=='CHAIN_INT8' and x['name']=='random_a')
    initial=input_image(d); gold,_=outputs(d); conv_raw,features=convolution(d); dense_raw,logits,pred=dense(d,features)
    p=Asm(); p.li(21,BASE)
    for off,length in [(0,0xa0),(0x180,0xa0)]:
        for i in range(off,off+length,4): p.li(10,int.from_bytes(initial[i:i+4],'little')); p.emit('sw',10,21,i)
    p.append(kernel('CHAIN_INT8',True),'cnn_'); p.label('kernel_end'); end_pc=len(p.ops)*4
    # Report bytes read directly from computed RAM, not embedded golden constants.
    p.li(21,0x20000100)
    def literal(b):
        p.li(10,b);p.emit('jal',31,'send_byte')
    for b in b'FVC1': literal(b)
    regions=[(0x800,96),(0x1000,24),(0x900,16),(0x1100,4),(0x1110,4)]
    for n,(offset,count) in enumerate(regions):
        p.li(18,BASE+offset);p.li(20,count);p.label('region_'+str(n));p.emit('lbu',10,18,0);p.emit('jal',31,'send_byte');p.emit('addi',18,18,1);p.emit('addi',20,20,-1);p.emit('bne',20,0,'region_'+str(n))
    for b in b'END!': literal(b)
    p.label('drain');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'drain')
    for addr,val in [(0x20000200,5),(0x20000000,1)]:p.li(21,addr);p.li(10,val);p.emit('sw',10,21,0)
    p.emit('ebreak')
    p.label('send_byte');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'send_byte');p.emit('sw',10,21,0)
    # Pace bytes to reduce Linux polling FIFO overrun risk. Not benchmark timing.
    p.li(12,1200);p.label('pace');p.emit('addi',12,12,-1);p.emit('bne',12,0,'pace');p.emit('jalr',0,31,0)
    encoded=words(p); model=run(encoded,bytearray(16384),end_pc=end_pc)
    assert model['status']==1 and model['total_custom']==100
    for i,v in gold: assert int.from_bytes(model['ram'][i*4:i*4+4],'little')==v
    packet=b'FVC1'+b''.join(model['ram'][off:off+n] for off,n in regions)+b'END!'
    assert len(packet)==152 and model['uart']==packet
    from protocol import decode_packet
    expected=dict(conv_raw=conv_raw,features=features,dense_raw=dense_raw,logits=logits,prediction=pred)
    assert decode_packet(packet)==expected
    # Only copy inputs needed by the original build; never touch historical files.
    WORK.mkdir(); (WORK/'programs').mkdir(); (WORK/'logs').mkdir(); (WORK/'verify').mkdir()
    for folder in ['rtl','board','constraints']: shutil.copytree(src/folder,WORK/folder)
    for name in ['build.tcl','create_project.tcl','ps_preset.tcl','record_fpga_identity.py','known_hosts']: shutil.copy2(src/name,WORK/name)
    rom=WORK/'programs/applications_demo.mem'; rom.write_text(''.join(f'{w:08x}\n' for w in encoded+[0]*(4096-len(encoded))))
    (WORK/'programs/cnn_demo.S').write_text(assembly(p))
    (WORK/'verify/expected_uart.mem').write_text(''.join(f'{b:02x}\n' for b in packet))
    shutil.copy2(HERE/'tb_cnn.sv',WORK/'verify/tb_cnn.sv')
    manifest=dict(case='random_a',input=d['input'],expected=expected,packet_bytes=len(packet),rom_sha256=digest(rom),source='Extension B CHAIN_INT8 random_a (synthetic fixed input and weights)',words=len(encoded),custom_instructions=100,benchmark=dict(rv32i=71325,custom=11583,source='Extension B Verification_Report.md, mode 0, original kernel only; not live FPGA timing'))
    (WORK/'cnn_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('PASS machine-code model, RAM outputs, UART packet:',len(encoded),'ROM words;',len(packet),'bytes')
    print('Next: python build_cnn.py --vivado /path/to/vivado')
if __name__=='__main__':main()
