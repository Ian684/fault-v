"""Add event taps and a one-cycle RVFI register to the generated G3 CPU copy."""
from pathlib import Path

# The upstream csrw checker demands every bit be writable. For WARL use
# csrc_const on fixed bits after write/read instead.
regs = {
    'mvendorid': 0xf11, 'marchid': 0xf12, 'mimpid': 0xf13, 'mhartid': 0xf14, 'mconfigptr': 0xf15,
    'mstatus': 0x300, 'misa': 0x301, 'mie': 0x304, 'mtvec': 0x305, 'mcounteren': 0x306,
    'menvcfg': 0x30a, 'mstatush': 0x310, 'menvcfgh': 0x31a, 'mcountinhibit': 0x320,
    'mscratch': 0x340, 'mepc': 0x341, 'mcause': 0x342, 'mtval': 0x343, 'mip': 0x344,
    'mcycle': 0xb00, 'minstret': 0xb02, 'mfvhalt': 0x7c0,
}
# H2T-2: mstatus MIE, MPIE, MPP (WARL 00/11), MPRV and TW are writable.
mutable = dict(mstatus=0x88 | 0x1800 | 1 << 17 | 1 << 21, mie=0x888, mtvec=0xfffffffc, mepc=0xfffffffc, mcounteren=7,
               mcause=0x8000000f, mip=0x888, mfvhalt=1)
cfg = Path('checks.cfg')
s = cfg.read_text()
s = s[:s.index('[depth]')] + """[depth]
pc_fwd 20 32
pc_bwd 20 32
ill 16
fault 16
csr_ill 16
csrw_mvendorid 16
csrw_marchid 16
csrw_mimpid 16
csrw_mhartid 16
csrw_mconfigptr 16
csrw_mscratch 16
csrw_mtval 16
csrw_mcycle 16
csrw_minstret 16
csrc_const 1 16

[illegal_csrs]
302 m rw
c00 m w
c01 m w
c02 m w
c80 m w
c81 m w
c82 m w

[csrs]
""" + s[s.index('[defines]'):]
lines = []
for name, addr in regs.items():
    test = name
    if addr < 0xb00 and name not in ('mscratch', 'mtval'):
        mask = 0xffffffff ^ mutable.get(name, 0)
        const = {'misa': 0x40901100}.get(name, 0)
        test += f" const=32'h{const:08x}_mask=32'h{mask:08x}"
    if name == 'mfvhalt':
        lines.append('[custom_csrs]\n7c0 m ' + test)
    else:
        lines.append(test)
cfg.write_text(s.replace('[defines]', '\n'.join(lines) + '\n\n[defines]\n`define RISCV_FORMAL_MEM_FAULT'))

tap = Path('fault_v_cpu_tap.sv')
t = tap.read_text().replace('    input logic clk, rst,', '''    output logic exc, intr, entry, cw, pm,
    output logic [31:0] old_csr, new_csr, src1, entry_status, epc, bad,
    output logic [3:0] reason,
    input logic clk, rst,''')
tap.write_text(t.replace('endmodule', '''
    assign exc=halt_event && !interrupt_event;
    assign intr=interrupt_event;
    assign entry=trap;
    assign reason=event_cause;
    assign src1=rs1_data;
    assign pm=u_csr.priv_m;
    assign cw=u_csr.write_en;
    assign old_csr=csr_data;
    assign new_csr=u_csr.new_value;
    assign entry_status=u_csr.entry_status;
    assign epc=event_pc;
    assign bad=tval;
endmodule'''))

w = Path('rvfi_wrapper.sv')
s = '// H2T CSR, exception and PC checks only.\nmodule rvfi_wrapper (' + w.read_text().split('module rvfi_wrapper (')[1].split('    // ---- data-memory')[0]
s = s.replace('    fault_v_cpu_tap uut (', '''
    wire exc,intr,entry,cw,pm;
    wire [31:0] old_csr,new_csr,src1,entry_status,epc,bad,trap_cause;
    wire [3:0] reason;
    `rvformal_rand_reg sw,timer,reject;
    `rvformal_rand_reg [63:0] ticks;
    fault_v_cpu_tap uut (
        .exc(exc),.intr(intr),.entry(entry),.cw(cw),.pm(pm),.reason(reason),.trap_cause(trap_cause),
        .old_csr(old_csr),.new_csr(new_csr),.src1(src1),.entry_status(entry_status),.epc(epc),.bad(bad),''')
s = s.replace(".msip(1'b0),.mtip(1'b0)", ".msip(sw),.mtip(timer)")
s = s.replace(".reject_data(1'b0)", ".reject_data(reject)").replace(".mtime(64'b0)", ".mtime(ticks)")
s += """
    reg q, fault, entered, first, pending_irq, wr, mm;
    reg [63:0] ord;
    reg [31:0] insn, ip, rd, rs, oldval, val, status, tv;
    reg [4:0] dest;
    reg [3:0] why, lanes;
    always @(posedge clock) begin
        if(reset) begin q<=0; ord<=0; pending_irq<=0; end
        else begin
            q<=retire_valid || exc;
            if(q) ord<=ord+1;
            if(intr) pending_irq<=1;
            if(retire_valid || exc) pending_irq<=0;
        end
        first<=pending_irq;
        fault<=exc; entered<=entry; why<=reason; mm<=pm;
        insn<=exc && reason==3 ? 0 : retire_instruction;
        ip<=exc ? epc : retire_pc;
        dest<=retire_rd_addr; rd<=retire_rd_data; rs<=src1;
        oldval<=old_csr; val<=new_csr; wr<=cw; status<=entry_status; tv<=bad;
        lanes<=(tap_mem_size==0 ? 4'd1 : tap_mem_size==1 ? 4'd3 : 4'd15) << tap_aluout[1:0];
    end
    assign rvfi_valid=q;
    assign rvfi_order=ord;
    assign rvfi_insn=insn;
    assign rvfi_trap=fault;
    assign rvfi_intr=first;
    assign rvfi_halt=halted;
    assign rvfi_mode=mm ? 3 : 0;          // H2T-2: privilege of the retiring instruction
    assign rvfi_ixl=1;
    assign rvfi_pc_rdata=ip;
    assign rvfi_pc_wdata=pc;
    assign rvfi_rd_addr=dest;
    assign rvfi_rd_wdata=rd;
    assign rvfi_rs1_addr=insn[19:15];
    assign rvfi_rs1_rdata=rs;
    assign rvfi_mem_fault=entered && (why==3 || why==6 || why==7);
    assign rvfi_mem_fault_rmask=entered && why==6 ? lanes : 0;
    assign rvfi_mem_fault_wmask=entered && why==7 ? lanes : 0;
    reg [3:0] stores;
    always @(posedge clock)
        stores<=dmem_rsp_valid && dmem_rsp_ready && !dmem_rsp_err && dmem_req_write ? dmem_req_wstrb : 0;
    assign rvfi_mem_wmask=stores;
    wire [11:0] a=insn[31:20];
    wire op=insn[6:0]==7'h73 && insn[13:12]!=0;
    // Check the whole zero-valued HPM family with symbolic CSR address.
    wire hpm=(a>=12'h323 && a<=12'h33f) ||
             ((a[11:8]==11 || a[11:8]==12) && a[6:5]==0 && a[4:0]>=3);
    // H2T-2: in U-mode every HPM-family access traps (mcounteren HPM bits are hardwired 0; 0x323/0xB03 are M-level).
    // M-mode keeps the H2T-1 rule: reads return 0, writes to the read-only user counters trap.
    always @(posedge clock) if (!reset && q && op && hpm) begin
        assert(fault == (!mm || (a[11:8]==12 && (insn[13:12]==1 || insn[19:15]!=0))));
        if(mm) assert(rd==0);
        if(wr) assert(val==0);
    end
"""
for name, addr in regs.items():
    tag = 'rvfi_csr_' + name
    hit = f"(a==12'h{addr:x})"
    value = 'val'
    write = f'(wr && {hit})'
    if name in ('mcycle', 'minstret'):
        hit = f"(a==12'h{addr:x} || a==12'h{addr+128:x})"
        write = f'(wr && {hit})'
    implicit = dict(mcause='trap_cause', mtval='tv', mepc='ip', mstatus='status')
    if name in implicit:
        write += ' || entered'
        value = f'entered ? {implicit[name]} : val'
    for field, expr in [('rdata','oldval'), ('wdata',value), ('rmask',f"op && {hit} ? -1 : 0"),
                        ('wmask', f"{write} ? -1 : 0")]:
        if name in ('mcycle', 'minstret'):
            expr = expr.replace('-1 : 0', "32'hffffffff : 32'b0")
            expr = f"({{32'b0, ({expr})}} << (a[7] ? 32 : 0))"
        s += f'    assign {tag}_{field}={expr};\n'
w.write_text(s+'endmodule\n')
