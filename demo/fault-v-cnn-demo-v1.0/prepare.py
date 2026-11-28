"""One ROM, four cases, three execution modes; exact fetch-to-fetch PL counter."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; WORK=HERE/'cnn_build'; STAGE='history/17_extension_c_streaming'; BASELINE='history/16_extension_b_int8_apps'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(path,old,new):
    text=path.read_text(encoding="utf-8"); assert text.count(old)==1,(path,old); path.write_text(text.replace(old,new),encoding="utf-8")
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=HERE.parent.parent);a=ap.parse_args();src=(a.repo/STAGE).resolve()
    if WORK.exists():raise SystemExit('cnn_build exists; rename before retrying')
    baseline=(a.repo/BASELINE).resolve()
    required=[baseline/n for n in ('application_models.py','application_asm.py','binary_model.py')]+[src/n for n in ('rtl','board','constraints','build.tcl','create_project.tcl','ps_preset.tcl','record_fpga_identity.py','known_hosts')]
    missing=[str(p) for p in required if not p.exists()]
    if missing:raise SystemExit('Original repository source missing:\n'+'\n'.join(missing))
    sys.path.insert(0,str(baseline))
    from application_models import input_image,outputs,convolution,dense,control
    from application_asm import Asm,kernel,words,assembly,BASE,conv
    from stream_kernel import append_stream,engine_model
    from protocol import decode_packet
    model=json.loads((HERE/'model.json').read_text(encoding='utf-8'))
    # Extend only a local copy of the interpreter with GPIO input semantics.
    code=(baseline/'binary_model.py').read_text(encoding='utf-8'); old='def run(words,initial,end_pc=None):';assert code.count(old)==1;code=code.replace(old,'def run(words,initial,end_pc=None,gpio=0):')
    old='elif address in [0x20000000,0x20000100,0x20000104,0x20000200] and size==4:';assert code.count(old)==1;code=code.replace(old,'elif address==0x20000204 and size==4 and not isstore:\n    value=gpio;write=True\n   '+old)
    code=engine_model(code);ns={};exec(compile(code,str(baseline/'binary_model.py'),'exec'),ns);run=ns['run']
    p=Asm(); p.li(21,BASE);p.li(18,0x20000204);p.emit('lw',17,18,0);p.emit('andi',17,17,15);p.emit('sw',17,21,0x700);p.emit('andi',16,17,3)
    cases=[];initials=[]
    for e in model['examples']:
        d=dict(app='CHAIN_INT8',name=str(e['id']),input=e['input'],conv_weights=model['conv_weights'],conv_bias=model['conv_bias'],conv_control=[control(*model['conv_scale'])]*3,fc_input=[0]*24,fc_weights=model['fc_weights'],fc_bias=model['fc_bias'],fc_control=[control(*model['fc_scale'])]*4)
        initial=input_image(d);initials.append(initial);raw,f=convolution(d);dr,l,pred=dense(d,f);assert pred==e['id'];cases.append(dict(**e,expected=dict(conv_raw=raw,features=f,dense_raw=dr,logits=l,prediction=pred)))
    def initialize(initial,off,length):
        for i in range(off,off+length,4):p.li(10,int.from_bytes(initial[i:i+4],'little'));p.emit('sw',10,21,i)
    for off,length in [(0x40,0x60),(0x180,0xa0)]:initialize(initials[0],off,length)
    for i in range(3):p.li(10,i);p.emit('beq',16,10,'case'+str(i))
    p.emit('jal',0,'case3')
    for i,initial in enumerate(initials):
        p.label('case'+str(i));initialize(initial,0,20);p.emit('jal',0,'compute')
    p.label('compute');p.emit('andi',10,17,12);p.emit('beq',10,0,'rv_start');p.li(11,4);p.emit('beq',10,11,'custom_start');p.li(11,8);p.emit('beq',10,11,'stream_start');p.emit('jal',0,'stream_fail')
    p.label('rv_start');p.append(kernel('CHAIN_INT8',False),'rv_');p.label('rv_end');p.emit('jal',0,'report')
    p.label('custom_start');p.append(kernel('CHAIN_INT8',True),'custom_');p.label('custom_end');p.emit('jal',0,'report')
    p.label('stream_start');append_stream(p,conv);p.label('stream_end');p.label('report')
    bounds={mode:(p.labels[mode+'_start'],p.labels[mode+'_end']) for mode in ('rv','custom','stream')}
    p.li(21,0x20000100)
    def literal(b):p.li(10,b);p.emit('jal',31,'send_byte')
    for b in b'FVC4':literal(b)
    p.li(18,BASE+0x700);p.emit('lbu',10,18,0);p.emit('jal',31,'send_byte')
    regions=[(0x800,96),(0x1000,24),(0x900,16),(0x1100,4),(0x1110,4)]
    for n,(offset,count) in enumerate(regions):
        p.li(18,BASE+offset);p.li(20,count);p.label('region_'+str(n));p.emit('lbu',10,18,0);p.emit('jal',31,'send_byte');p.emit('addi',18,18,1);p.emit('addi',20,20,-1);p.emit('bne',20,0,'region_'+str(n))
    for b in b'END!':literal(b)
    p.label('drain');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'drain')
    for addr,val in [(0x20000200,5),(0x20000000,1)]:p.li(21,addr);p.li(10,val);p.emit('sw',10,21,0)
    p.emit('ebreak');p.label('send_byte');p.emit('lw',11,21,4);p.emit('andi',11,11,1);p.emit('beq',11,0,'send_byte');p.emit('sw',10,21,0);p.li(12,1200);p.label('pace');p.emit('addi',12,12,-1);p.emit('bne',12,0,'pace');p.emit('jalr',0,31,0)
    p.label('stream_fail');p.li(21,0x20000200);p.li(10,15);p.emit('sw',10,21,0);p.li(21,0x20000000);p.li(10,2);p.emit('sw',10,21,0);p.emit('ebreak')
    encoded=words(p);packets=[];expected_cycles=[]
    # Independent cycle formula from Extension B verified fast-memory testbench.
    # Measure precisely from first kernel instruction fetch to next instruction fetch.
    for variant in (0,1,2):
        body=kernel('CHAIN_INT8',bool(variant));end_pc=len(body.ops)*4;body.emit('ebreak');standalone=words(body)
        for case,initial in zip(cases,initials):
            selector=case['id']+4*variant
            reference=run(standalone,initial,end_pc=end_pc)
            c=reference['counts'];assert c['custom']==(100 if variant else 0)
            cycles=6*c['instructions']+4*c['loads']+3*c['stores']+c['extra'];assert 0<cycles<0x7ffff
            if variant==2:cycles=0 # captured by independent RTL measurement, never the atomic model
            mode=('rv32i','custom','stream')[variant]
            case.setdefault('cycles_expected',{})[mode]=cycles
            m=run(encoded,bytearray(0x11000),end_pc=0,gpio=selector);assert m['status']==1 and m['total_custom']==(0,100,76)[variant];assert m['jobs']==([1,4] if variant==2 else [0,0])
            packet=b'FVC4'+bytes([selector])+b''.join(m['ram'][off:off+n] for off,n in regions)+b'END!';assert len(packet)==153 and m['uart']==packet
            assert decode_packet(packet,case['id'],variant)==case['expected']
            for off,n in regions:assert m['ram'][off:off+n]==reference['ram'][off:off+n]
            packets.append(packet);expected_cycles.append(cycles)
            print('PASS functional selector',selector,case['label'],'expected cycles',cycles if cycles else 'RTL pending')
    WORK.mkdir();(WORK/'programs').mkdir();(WORK/'logs').mkdir();(WORK/'verify').mkdir()
    for folder in ['rtl','board','constraints']:shutil.copytree(src/folder,WORK/folder)
    for name in ['build.tcl','create_project.tcl','ps_preset.tcl','record_fpga_identity.py','known_hosts']:shutil.copy2(src/name,WORK/name)
    # Isolated competition-only instrumentation; original core and history untouched.
    # AXI GPIO bit 0 = run, bits 2:1 = case, bits 4:3 = variant.
    replace(WORK/'create_project.tcl','CONFIG.C_GPIO_WIDTH 1 CONFIG.C_ALL_OUTPUTS','CONFIG.C_GPIO_WIDTH 5 CONFIG.C_ALL_OUTPUTS')
    replace(WORK/'board/fault_v_payload.v','input wire run,btn_reset,','input wire [4:0] run,\n    input wire btn_reset,')
    wrapper=WORK/'board/fault_v_payload.sv'
    replace(wrapper,'input wire run,','input wire [4:0] run,')
    replace(wrapper,'|| !run;','|| !run[0];')
    replace(wrapper,'.gpio_in(sw_sync)','.gpio_in(run[4:1])')
    # Extend GPIO input by two bits in the isolated SoC and IO only; CPU is unmodified.
    for name in ('fault_v_soc.sv','fault_v_io.sv'):
        replace(WORK/'rtl'/name,'input logic [1:0] gpio_in','input logic [3:0] gpio_in')
    replace(WORK/'rtl/fault_v_io.sv',"{30'b0,gpio_in}","{28'b0,gpio_in}")
    soc=WORK/'rtl/fault_v_soc.sv'
    replace(soc,'output logic [4:0] retire_rd_addr','output logic [4:0] retire_rd_addr,\n    output wire benchmark_fetch_valid,\n    output wire [31:0] benchmark_fetch_addr')
    replace(soc,'    fault_v_cpu u_cpu(.*);','    assign benchmark_fetch_valid=imem_req_valid && imem_req_ready;\n    assign benchmark_fetch_addr=imem_req_addr;\n    fault_v_cpu u_cpu(.*);')
    counter=(HERE/'cycle_counter.sv').read_text(encoding='utf-8')
    for key,val in ((mode+'_'+edge,bounds[mode][i]) for mode in ('rv','custom','stream') for i,edge in enumerate(('start','end'))):
        counter=counter.replace('@'+key.upper()+'@',f"32'h{val:08x}")
    assert '@' not in counter.replace('@(posedge clk)','')
    replace(wrapper,"    assign debug_status={16'b0,halt_cause,6'b0,halted,program_status[1:0]};",counter+"\n    assign debug_status={bench_cycles,halt_cause,6'b0,halted,program_status[1:0]};")
    replace(wrapper,'.retire_pc(),.retire_instruction(),.retire_rd_data(),.retire_rd_addr());','.retire_pc(),.retire_instruction(),.retire_rd_data(),.retire_rd_addr(),\n        .benchmark_fetch_valid(bench_fetch),.benchmark_fetch_addr(bench_addr));')
    rom=WORK/'programs/stream_demo.mem';rom.write_text(''.join(f'{w:08x}\n' for w in encoded+[0]*(4096-len(encoded))))
    (WORK/'programs/cnn_demo.S').write_text(assembly(p));(WORK/'verify/expected_cycles.mem').write_text(''.join(f'{c:05x}\n' for c in expected_cycles));(WORK/'verify/expected_uart.mem').write_text(''.join(f'{b:02x}\n' for packet in packets for b in packet));shutil.copy2(HERE/'tb_cnn.sv',WORK/'verify/tb_cnn.sv')
    manifest=dict(cases=cases,training=model['training'],packet_bytes=153,rom_sha256=digest(rom),words=len(encoded),custom_instructions={'rv32i':0,'custom':100,'stream':76},measurement='fetch-to-fetch, kernel only, 50 MHz',bounds=bounds)
    (WORK/'cnn_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS all twelve functional selections;',len(encoded),'ROM words; 153 bytes each')
if __name__=='__main__':main()
