"""riscv-formal on the pipelined core: python3 prepare.py <repo v2> <mode insn|csr|pc>    (in cores/pipeline of a riscv-formal copy)
Reuses the checks, the wrapper and the CSR additions of H2T (verify/rvfi, verify/h2t/formal_csr.py). Different here:
 - operands and the next pc of an instruction are carried along the pipeline (tap copy of the core; the core itself is not changed);
 - the solver may answer a fetch only if one is under way (up to six), H2T has one at a time and ignores other answers.
Mode pc is mode csr for the check pc_fwd, with four helper assertions in every cycle, which the solver may use once it has proved them:
 0: a jump that D followed: the target from the adder in D equals the one from the ALU in X;   1, 2, 3: the pc in M, X and D is the next pc of the
 instruction before it. The next pc of a followed jump is then reported from D. pc_fwd and the assertions together mean the same as pc_fwd alone
 in mode csr, but nothing has to be proved again for every pair of instructions."""
import re
import subprocess
import sys
from pathlib import Path

V2, mode = Path(sys.argv[1]), sys.argv[2]


def swap(t, *pairs):
    for a, b in pairs:
        assert t.count(a) == 1, (a, t.count(a))
        t = t.replace(a, b)
    return t


core = (V2 / "p9/pipeline/rtl/fault_v_cpu.sv").read_text()
core = swap(core, ("module fault_v_cpu (", "module fault_v_cpu_tap ("), ("    output logic [4:0] retire_rd_addr\n);", """    output logic [4:0] retire_rd_addr,
    output logic [31:0] tap_a_reg, tap_b_reg, tap_aluout, tap_next,
    output fault_v_pkg::mem_size_t tap_mem_size,
    output fault_v_pkg::instr_class_t tap_instr_class
);"""))
end = core.rindex("endmodule")
core = core[:end] + """    logic [31:0] m_a, m_b, m_next, rs1_data;
    always_ff @(posedge clk) if (x_go) begin m_a <= x_a; m_b <= x_b; m_next <= x_link || (x.kind==IC_BRANCH && taken) ? {alu_result[31:1], 1'b0} : x_pc4; end
    assign tap_a_reg = m_a, tap_b_reg = m_b, tap_aluout = m_result, tap_mem_size = m.size, tap_instr_class = m_commit ? m.kind : IC_INVALID;
    assign tap_next = halt_event ? (halt_mode ? event_pc : mtvec) : m_commit ? m_next : mret ? mepc : d_pc + 32'd4;
    assign rs1_data = rf_rs1;
endmodule
"""
if mode == "pc":
    core = swap(core, ("m_next <= x_link || (x.kind==IC_BRANCH && taken) ? {alu_result[31:1], 1'b0} : x_pc4; end\n", """m_next <= x_next; end
    always_ff @(posedge clk) if (issue) x_d_target <= d_target;
    assign x_next = !(x_link || (x.kind==IC_BRANCH && taken)) ? x_pc4 : x_followed ? x_d_target : {alu_result[31:1], 1'b0};
    always_ff @(posedge clk) if (rst) seen <= 0; else if (halt_event || instr_done) begin seen <= 1; last_next <= tap_next; end
    wire x_plain = !x_fault && !x_misaligned, m_plain = !m_fetch_fault && !m_misaligned;       // else M raises an exception, what follows is dropped
    wire [31:0] after_m = m_valid ? m_next : last_next;
    wire known = m_valid ? m_plain : seen;
    assign tap_same[0] = !(x_valid && x_followed && !x_fault) || x_d_target == {alu_result[31:1], 1'b0};
    assign tap_same[1] = !(m_valid && seen) || m.pc == last_next;
    assign tap_same[2] = !(x_valid && known) || x.pc == after_m;
    assign tap_same[3] = x_jump || !(x_valid ? x_plain : known) || d_pc == (x_valid ? x_next : after_m);
"""), ("    logic [31:0] m_a, m_b, m_next, rs1_data;", "    logic [31:0] m_a, m_b, m_next, rs1_data, x_d_target, x_next, last_next;\n    logic seen;"),
                ("    output fault_v_pkg::mem_size_t tap_mem_size,", "    output logic [3:0] tap_same,\n    output fault_v_pkg::mem_size_t tap_mem_size,"))
Path("fault_v_cpu_tap.sv").write_text(core)

cfg = (V2 / "verify/rvfi/checks.cfg").read_text()
cfg = re.sub(r"^- insn_\(div\|divu\|rem\|remu\)_ch0\n", "", cfg, flags=re.M)
Path("checks.cfg").write_text(swap(cfg, ("`define RISCV_FORMAL_ALIGNED_MEM\n", "`define RISCV_FORMAL_ALIGNED_MEM\n`define RISCV_FORMAL_ALTOPS\n")))
w = (V2 / "verify/rvfi/rvfi_wrapper.sv").read_text()
w = swap(w, (".clk(clock)", ".reject_data(1'b0),.msip(1'b0),.mtip(1'b0),.meip(1'b0),.mtime(64'b0),.clk(clock)"),
         ("    fault_v_cpu_tap uut (", """    wire [31:0] tap_next;
    reg [2:0] flying;
    always @(posedge clock) flying <= reset ? 0 : flying + (imem_req_valid && imem_req_ready) - (imem_rsp_valid && flying != 0);
    fault_v_cpu_tap uut ("""),
         (".imem_rsp_valid(imem_rsp_valid)", ".tap_next(tap_next), .imem_rsp_valid(imem_rsp_valid && flying != 0)"))
Path("rvfi_wrapper.sv").write_text(w)
if mode != "insn":
    subprocess.run([sys.executable, V2 / "verify/h2t/formal_csr.py"], check=True)
w = Path("rvfi_wrapper.sv").read_text()
w = swap(w, ("rvfi_pc_wdata=pc;" if mode != "insn" else "rvfi_pc_wdata = pc;", "rvfi_pc_wdata = next_pc;\n    reg [31:0] next_pc;\n    always @(posedge clock) next_pc <= tap_next;"))
if mode == "pc":
    w = swap(w, (".tap_next(tap_next),", ".tap_next(tap_next), .tap_same(tap_same),"), ("    wire [31:0] tap_next;\n", """    wire [31:0] tap_next;
    wire [3:0] tap_same;
    always @(posedge clock) if (!reset) begin assert(tap_same[0]); assert(tap_same[1]); assert(tap_same[2]); assert(tap_same[3]); end
"""))
Path("rvfi_wrapper.sv").write_text(w)
rtl = [V2 / f"rtl/v1_zmmul_p/{n}.sv" for n in "fault_v_pkg alu branch_compare custom_exec decoder imm_gen load_extract regfile store_align".split()]
rtl += [V2 / f"rtl/h2t/{n}.sv" for n in ("h2t_csr", "h2t_div", "h2t_pmp")] + [V2 / "p9/pipeline/rtl/h2t_fetch.sv", "fault_v_cpu_tap.sv"]
Path("elab.ys").write_text(f"""plugin -i slang
read_slang -D RISCV_FORMAL_ALTOPS {' '.join(map(str, rtl))} --top fault_v_cpu_tap
proc; flatten; opt_clean
hierarchy -top fault_v_cpu_tap
techmap t:$bwmux; opt_clean
write_verilog -noattr fv2_cpu_tap_flat.v
""")
