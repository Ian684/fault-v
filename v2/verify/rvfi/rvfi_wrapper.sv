// E20: riscv-formal wrapper for the Fault-V 2.0 CPU (rtl/v1_zmmul_p, multi-cycle RV32I + Zmmul).
// The core is fault_v_cpu_tap (read as the flat netlist fv2_cpu_tap_flat.v, see elab_tap.ys): a generated copy of the frozen fault_v_cpu with read-only tap outputs,
// proven equivalent on all original outputs by equiv_check.ys (negative control: equiv_check_mut.ys).
//
// RVFI is emitted one cycle after the core's retire pulse (instr_done), so rvfi_pc_wdata can be read
// from the core's architectural PC register, which is written on that same edge.
// Supported subset and assumptions (recorded in README.md):
//  - RV32I + Zmmul; no CSRs, no privilege modes, no interrupts, no FENCE.I.
//  - Every trap condition (illegal, ECALL/EBREAK, misaligned, access fault) halts the core; a halting
//    instruction never retires, so RVFI never reports rvfi_trap=1.
//  - Memory is word-aligned with byte masks (RISCV_FORMAL_ALIGNED_MEM).
//  - Bus handshakes (ready/valid/err/data) are unconstrained solver inputs.
module rvfi_wrapper (
    input clock,
    input reset,
    `RVFI_OUTPUTS
);
    (* keep *) `rvformal_rand_reg        imem_req_ready, imem_rsp_valid, imem_rsp_err;
    (* keep *) `rvformal_rand_reg [31:0] imem_rsp_data;
    (* keep *) `rvformal_rand_reg        dmem_req_ready, dmem_rsp_valid, dmem_rsp_err;
    (* keep *) `rvformal_rand_reg [31:0] dmem_rsp_data;

    wire imem_req_valid, imem_rsp_ready, dmem_req_valid, dmem_req_write, dmem_rsp_ready, halted;
    wire [31:0] imem_req_addr, dmem_req_addr, dmem_req_wdata, fault_pc, fault_addr, pc;
    wire [3:0] dmem_req_wstrb;
    wire [3:0] halt_cause;
    wire [4:0] state;
    wire retire_valid, retire_rd_we;
    wire [31:0] retire_pc, retire_instruction, retire_rd_data;
    wire [4:0] retire_rd_addr;
    wire [31:0] tap_a_reg, tap_b_reg, tap_aluout;
    wire [1:0] tap_mem_size;   // fault_v_pkg::mem_size_t: BYTE=0 HALF=1 WORD=2
    wire [3:0] tap_instr_class; // fault_v_pkg::instr_class_t: LOAD=2 STORE=3

    fault_v_cpu_tap uut (
        .clk(clock), .rst(reset),
        .imem_req_valid(imem_req_valid), .imem_req_ready(imem_req_ready), .imem_req_addr(imem_req_addr),
        .imem_rsp_valid(imem_rsp_valid), .imem_rsp_err(imem_rsp_err), .imem_rsp_data(imem_rsp_data),
        .imem_rsp_ready(imem_rsp_ready),
        .dmem_req_valid(dmem_req_valid), .dmem_req_ready(dmem_req_ready), .dmem_req_write(dmem_req_write),
        .dmem_req_addr(dmem_req_addr), .dmem_req_wdata(dmem_req_wdata), .dmem_req_wstrb(dmem_req_wstrb),
        .dmem_rsp_valid(dmem_rsp_valid), .dmem_rsp_err(dmem_rsp_err), .dmem_rsp_data(dmem_rsp_data),
        .dmem_rsp_ready(dmem_rsp_ready),
        .halted(halted), .halt_cause(halt_cause), .fault_pc(fault_pc), .fault_addr(fault_addr), .pc(pc),
        .state(state),
        .retire_valid(retire_valid), .retire_rd_we(retire_rd_we), .retire_pc(retire_pc),
        .retire_instruction(retire_instruction), .retire_rd_data(retire_rd_data), .retire_rd_addr(retire_rd_addr),
        .tap_a_reg(tap_a_reg), .tap_b_reg(tap_b_reg), .tap_aluout(tap_aluout),
        .tap_mem_size(tap_mem_size), .tap_instr_class(tap_instr_class)
    );

    // ---- data-memory transaction of the instruction in flight ----
    reg [31:0] m_addr, m_rdata, m_wdata;
    reg [3:0]  m_wmask;
    wire req_fire = dmem_req_valid && dmem_req_ready;
    wire rsp_fire = dmem_rsp_valid && dmem_rsp_ready && !dmem_rsp_err;
    always @(posedge clock) begin
        if (reset || retire_valid) begin
            m_addr <= 0; m_rdata <= 0; m_wdata <= 0; m_wmask <= 0;
        end else begin
            if (req_fire) begin
                m_addr <= dmem_req_addr;
                if (dmem_req_write) begin m_wdata <= dmem_req_wdata; m_wmask <= dmem_req_wstrb; end
            end
            if (rsp_fire && !dmem_req_write) m_rdata <= dmem_rsp_data;
        end
    end

    // ---- operands: which instructions read rs1 / rs2 (RV32I + Zmmul encodings) ----
    wire [6:0] opc = retire_instruction[6:0];
    wire uses_rs1 = opc == 7'b0110011 || opc == 7'b0010011 || opc == 7'b0000011 ||
                    opc == 7'b0100011 || opc == 7'b1100011 || opc == 7'b1100111;
    wire uses_rs2 = opc == 7'b0110011 || opc == 7'b0100011 || opc == 7'b1100011;
    wire [4:0] rs1_a = uses_rs1 ? retire_instruction[19:15] : 5'd0;
    wire [4:0] rs2_a = uses_rs2 ? retire_instruction[24:20] : 5'd0;
    wire is_load  = tap_instr_class == 4'd2;
    wire is_store = tap_instr_class == 4'd3;
    reg [3:0] lmask;
    always @* begin
        case (tap_mem_size)
            2'd0: lmask = 4'b0001 << tap_aluout[1:0];
            2'd1: lmask = 4'b0011 << tap_aluout[1:0];
            default:  lmask = 4'b1111;
        endcase
    end

    // ---- RVFI, registered one cycle after retire ----
    reg q_valid;
    reg [63:0] q_order;
    reg [31:0] q_insn;
    reg [31:0] q_pc_rdata;
    reg [4:0] q_rs1_addr;
    reg [4:0] q_rs2_addr;
    reg [31:0] q_rs1_rdata;
    reg [31:0] q_rs2_rdata;
    reg [4:0] q_rd_addr;
    reg [31:0] q_rd_wdata;
    reg [31:0] q_mem_addr;
    reg [3:0] q_mem_rmask;
    reg [31:0] q_mem_rdata;
    reg [3:0] q_mem_wmask;
    reg [31:0] q_mem_wdata;
    always @(posedge clock) begin
        if (reset) begin
            q_valid <= 0; q_order <= 0;
        end else begin
            q_valid <= retire_valid;
            if (q_valid) q_order <= q_order + 1;
        end
        if (retire_valid) begin
            q_insn      <= retire_instruction;
            q_pc_rdata  <= retire_pc;
            q_rs1_addr  <= rs1_a;
            q_rs2_addr  <= rs2_a;
            q_rs1_rdata <= rs1_a == 0 ? 32'd0 : tap_a_reg;
            q_rs2_rdata <= rs2_a == 0 ? 32'd0 : tap_b_reg;
            q_rd_addr   <= retire_rd_addr;
            q_rd_wdata  <= retire_rd_data;
            q_mem_addr  <= (is_load || is_store) ? m_addr : 32'd0;
            q_mem_rmask <= is_load ? lmask : 4'd0;
            q_mem_rdata <= is_load ? (rsp_fire ? dmem_rsp_data : m_rdata) : 32'd0;
            q_mem_wmask <= is_store ? m_wmask : 4'd0;
            q_mem_wdata <= is_store ? m_wdata : 32'd0;
        end
    end
    // PC register is written on the retire edge, so in the RVFI cycle it already holds the next PC.
    assign rvfi_valid = q_valid;
    assign rvfi_order = q_order;
    assign rvfi_insn = q_insn;
    assign rvfi_pc_rdata = q_pc_rdata;
    assign rvfi_rs1_addr = q_rs1_addr;
    assign rvfi_rs2_addr = q_rs2_addr;
    assign rvfi_rs1_rdata = q_rs1_rdata;
    assign rvfi_rs2_rdata = q_rs2_rdata;
    assign rvfi_rd_addr = q_rd_addr;
    assign rvfi_rd_wdata = q_rd_wdata;
    assign rvfi_mem_addr = q_mem_addr;
    assign rvfi_mem_rmask = q_mem_rmask;
    assign rvfi_mem_rdata = q_mem_rdata;
    assign rvfi_mem_wmask = q_mem_wmask;
    assign rvfi_mem_wdata = q_mem_wdata;
    assign rvfi_pc_wdata = pc;
    assign rvfi_trap = 1'b0;
    assign rvfi_halt = 1'b0;
    assign rvfi_intr = 1'b0;
    assign rvfi_mode = 2'd3;
    assign rvfi_ixl  = 2'd1;
endmodule
