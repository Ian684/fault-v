import hashlib,json,re,subprocess
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4
v2=Path(__file__).resolve().parents[3]
def git(*args):
    return subprocess.check_output(['git.exe',*args],cwd=v2)
base='9926a4e80f1fc5a87dd99d44a382b9b767a181db'
out=v2/'evidence/runs'/('h2t5_control_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid4().hex[:6])
out.mkdir()
print(out,flush=True)
rtl=v2/'rtl/h2t'
cur=(rtl/'control_fsm.sv').read_text()
old=git('show',base+':v2/rtl/h2t/control_fsm.sv').decode().replace('module control_fsm','module ref_fsm')
(out/'control_fsm.sv').write_text(cur)
(out/'ref_fsm.sv').write_text(old)
(out/'fault_v_pkg.sv').write_bytes((v2/'rtl/v1_zmmul_p/fault_v_pkg.sv').read_bytes())
cpu=(rtl/'fault_v_cpu.sv').read_text()
header=re.sub('//.*','',cur.split('module control_fsm (')[1].split(');')[0])
ports=re.findall(r'(input|output)\s+(\S+)\s+(\[.*?\]\s*)?([\w,\s]+?)(?=,\s*(?:input|output)|$)',header)
inputs=['input logic reset','input logic [31:0] next_ir']
outputs=[]
for direction,kind,width,names in ports:
    for n in names.split(','):
        n=n.strip()
        if direction=='output': outputs.append(n)
        elif n not in ('rst','ir','wfi','csr','mret'): inputs.append('input '+kind+' '+width+n)
assert 'clk' in inputs[2] and 'fault_addr' in outputs
code='\x60timescale 1ns/1ps\nmodule check_control('+',\n'.join(inputs)+');\nimport fault_v_pkg::*;\n'
code+='logic started=0; wire rst=!started || reset; logic [31:0] ir;\n'
code+='\n'.join(re.findall(r'    wire (?:csr |mret |wfi |csr_commit )[^;]+;',cpu))+'\n'
code+='wire csr_illegal=illegal; wire cpu_state_t state=dut.state;\n'
for mod,inst in [('ref_fsm','gold'),('control_fsm','dut')]:
    code+=mod+' '+inst+'('+','.join('.'+n+'()' for n in outputs)+',.*);\n'
code+='always_ff @(posedge clk) begin started<=1; if(rst) ir<=0; else if(dut.ir_we) ir<=next_ir; if(started) begin\n'
for n in outputs: code+='assert(gold.'+n+'==dut.'+n+');\n'
code+='assert(csr_commit==(csr && gold.instr_done));\nend end endmodule\n'
# Declare referenced signals before the extracted commit expression.
commit=re.search('    wire csr_commit [^;]+;',code)[0]
code=code.replace(commit,'').replace('always_ff',commit+'\nalways_ff')
code=code.replace('instr_class_t instr_class','instr_class_t next_class').replace('mem_size_t mem_size','mem_size_t next_size')
staging=cpu[cpu.index('    logic store_q;'):cpu.index('    store_align u_store')]
code=code.replace(commit,commit+"""
instr_class_t instr_class;
mem_size_t mem_size;
wire ab_we=dut.ab_we;
always_ff @(posedge clk) begin
    if (rst) begin instr_class<=IC_INVALID; mem_size<=MEM_WORD; end
    else if (dut.ir_we) begin instr_class<=next_class; mem_size<=next_size; end
end
"""+staging)
code=code.replace('end end endmodule',"""
assert(!(csr_commit && (gold.halt_event || (gold.instr_done && mret))));
if(state==ST_MEM_CHECK || dut.dmem_req_valid || state==ST_STORE_WAIT) begin
    assert(store_q==(instr_class==IC_STORE));
    assert(store_size_q==mem_size);
end
end end endmodule""")
decl=code[code.index('instr_class_t instr_class;'):code.index('always_ff @(posedge clk) begin\n    if (rst) begin instr_class')]
code=code.replace(decl,'').replace('ref_fsm gold',decl+'ref_fsm gold')
(out/'check.sv').write_text(code)
(out/'control.sby').write_text('''[options]
mode prove
[engines]
abc pdr
[script]
plugin -i slang
read_slang --top check_control fault_v_pkg.sv ref_fsm.sv control_fsm.sv check.sv
prep -flatten
[files]
fault_v_pkg.sv
ref_fsm.sv
control_fsm.sv
check.sv
''')
import os
cmd=['docker','run','--rm','--network','none','--pull=never','--user',f'{os.getuid()}:{os.getgid()}','--memory=3000m','--memory-swap=3000m','--cpus=2','-v',f'{out}:/work','-w','/work','ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302','sby','control.sby']
meta=dict(commit=base,dirty=git('status','--porcelain').decode().splitlines(),command=cmd,sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*out.iterdir(),Path(__file__),rtl/'fault_v_cpu.sv']})
(out/'meta.json').write_text(json.dumps(meta,indent=2)+'\n')
with (out/'formal.log').open('w') as f:
    proc=subprocess.run(cmd,cwd=out,stdout=f,stderr=subprocess.STDOUT)
print((out/'formal.log').read_text()[-1200:])
proc.check_returncode()

