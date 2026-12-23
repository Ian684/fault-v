// Bench wrapper of one core: brings the signals of the trace to the top. Defines: P9_CLIC, P9_SMODE, P9_DEBUG, P9_PIPELINE.
module cosim_top #(parameter logic [31:0] DMEM_BYTES = 32'h4000, DMEM_BASE = 32'h1000_0000) (
    input  logic clk, rst,
    input  logic [31:0] lines,                 // interrupt lines by CLIC id: 3 msip, 7 mtip, 11 meip, 17-24 PLIC sources; 9 seip
    input  logic [63:0] mtime,
    output logic imem_req_valid, output logic [31:0] imem_req_addr, input logic imem_req_ready,
    input  logic imem_rsp_valid, imem_rsp_err, input logic [31:0] imem_rsp_data, output logic imem_rsp_ready,
    output logic dmem_req_valid, dmem_req_write, output logic [31:0] dmem_req_addr, dmem_req_wdata, output logic [3:0] dmem_req_wstrb, input logic dmem_req_ready,
    input  logic dmem_rsp_valid, dmem_rsp_err, input logic [31:0] dmem_rsp_data, output logic dmem_rsp_ready,
    output logic halted, output logic [3:0] halt_cause,
    output logic retire, trap, irq, deciding, decoding, table_done, state_change,
    output logic [31:0] pc, insn, rd_data, epc, cause, tval, maddr, mdr,
    output logic [4:0] rd, output logic [3:0] rmask,
    output logic [63:0] issued,                // P9_PIPELINE: cycle in which the instruction of this event left D
    output logic [31:0] csr [16]
);
    import fault_v_pkg::*;
    logic trap_seen; logic [31:0] trap_cause, fault_pc, fault_addr, fetch_pc, retire_pc, retire_instruction, retire_rd_data; logic [4:0] retire_rd_addr;
    cpu_state_t state; halt_cause_t hc; logic retire_valid, retire_rd_we, reject_data;
    assign halt_cause = hc;
    // Data map: RAM at 0x10000000, devices at 0x40000000 (0x000 random read, 0x100 bus error, 0x200 interrupt lines)
    assign reject_data = !(dmem_req_addr - DMEM_BASE < DMEM_BYTES || dmem_req_addr[31:12] == 20'h40000);
    fault_v_cpu
`ifdef P9_SMODE
    // DMEM_BASE = 0x80000000: one memory for instructions and data (smode/arch)
    #(.FETCH_LIMIT(DMEM_BASE[31] ? 34'h1_0000_0000 : 34'h4000), .TABLES({2'b00, DMEM_BASE[31:28]}))
`endif
    dut(.clk, .rst, .msip(lines[3]), .mtip(lines[7]), .meip(lines[11]), .reject_data, .mtime, .trap_seen, .trap_cause,
        .imem_req_valid, .imem_req_ready, .imem_req_addr, .imem_rsp_valid, .imem_rsp_err, .imem_rsp_data, .imem_rsp_ready,
        .dmem_req_valid, .dmem_req_ready, .dmem_req_write, .dmem_req_addr, .dmem_req_wdata, .dmem_req_wstrb,
        .dmem_rsp_valid, .dmem_rsp_err, .dmem_rsp_data, .dmem_rsp_ready, .halted, .halt_cause(hc), .fault_pc, .fault_addr, .pc(fetch_pc), .state,
`ifdef P9_CLIC
        .clic_src(lines[24:17]),
`endif
`ifdef P9_SMODE
        .seip(lines[9]),
`endif
`ifdef P9_DEBUG
        .dbg_haltreq(1'b0), .dbg_resumereq(1'b0), .dbg_resethaltreq(1'b0), .dbg_go(1'b0), .dbg_go_first(1'b0), .dbg_insn(32'd0), .dbg_data0(32'd0), .data_hold(1'b0),
        .dbg_mode(), .dbg_resumed(), .dbg_run_done(), .dbg_run_failed(), .dbg_data0_we(), .dbg_index(), .dbg_data0_wdata(), .data_busy(),
`endif
        .retire_valid, .retire_rd_we, .retire_pc, .retire_instruction, .retire_rd_data, .retire_rd_addr);
    assign retire = retire_valid, trap = dut.trap, irq = dut.interrupt_event;
`ifdef P9_PIPELINE
    logic [63:0] x_at, m_at, d_at;
    always_ff @(posedge clk) begin if (!dut.sleeping) d_at <= mtime; if (dut.issue) x_at <= mtime; if (dut.x_go) m_at <= x_at; end
    assign issued = dut.m_commit || dut.m_trap ? m_at : dut.sleeping ? d_at : mtime, deciding = 0;
    assign maddr = dut.m_result, mdr = dmem_rsp_data;
    assign rmask = dut.m_commit && dut.m_load ? (dut.m.size == MEM_BYTE ? 4'd1 : dut.m.size == MEM_HALF ? 4'd3 : 4'd15) << maddr[1:0] : 4'd0;
    assign state_change = trap || (dut.d_commit && (dut.mret || dut.csr));
`else
    assign issued = 0;
    assign deciding = !rst && state == ST_FETCH && !dut.mem_pending
`ifdef P9_CLIC
        && !dut.table_fetch
`endif
        ;
`endif
    assign decoding = state == ST_DECODE;
    assign pc = retire_pc, insn = retire_instruction, rd = retire_rd_addr, rd_data = retire_rd_data;
    assign epc = dut.event_pc, cause = dut.cause, tval = dut.tval;
`ifndef P9_PIPELINE
    assign maddr = dut.aluout, mdr = dut.mdr;
    assign rmask = retire_valid && dut.instr_class == IC_LOAD ? (dut.mem_size == MEM_BYTE ? 4'd1 : dut.mem_size == MEM_HALF ? 4'd3 : 4'd15) << maddr[1:0] : 4'd0;
    assign state_change = trap || (retire && (dut.mret || dut.csr_commit
`ifdef P9_SMODE
        || dut.sret
`endif
        ));
`endif
`ifdef P9_SMODE
    assign csr[0] = dut.u_csr.priv;
`else
    assign csr[0] = {30'b0, dut.u_csr.priv_m, dut.u_csr.priv_m};
`endif
    assign csr[1] = dut.u_csr.mstatus, csr[2] = dut.u_csr.mepc, csr[3] = dut.u_csr.mcause, csr[4] = dut.u_csr.mtval;
    assign csr[5] = dut.u_csr.mtvec, csr[6] = dut.u_csr.mie, csr[7] = dut.u_csr.mscratch;
`ifdef P9_CLIC
    assign table_done = dut.table_done;
    assign csr[8] = {dut.u_csr.mil, dut.u_csr.mpil, dut.u_csr.mintthresh, 6'b0, dut.u_csr.clic, dut.u_csr.clic_en};
    assign csr[9] = dut.u_csr.u_clic.pend, csr[10] = dut.u_csr.u_clic.ie, csr[11] = {dut.u_csr.mtvt, 6'b0, dut.u_csr.minhv};
    assign csr[12] = {19'b0, dut.u_csr.miselect}, csr[13] = 0, csr[14] = 0, csr[15] = 0;
`elsif P9_SMODE
    assign table_done = 0;
    assign csr[8] = {dut.u_csr.medeleg[15:0], 6'b0, dut.u_csr.mideleg, dut.s_en}, csr[9] = dut.sepc, csr[10] = dut.u_csr.scause, csr[11] = dut.u_csr.stval;
    assign csr[12] = dut.stvec, csr[13] = dut.u_csr.sscratch, csr[14] = {dut.satp_mode, 9'b0, dut.satp_ppn};
    assign csr[15] = {13'b0, dut.u_csr.scounteren[2:0], 2'b0, dut.u_csr.sfiom, dut.u_csr.mfiom, 2'b0, dut.u_csr.seip_sw, 3'b0, dut.u_csr.stip, 3'b0, dut.u_csr.ssip, 1'b0};
`else
    assign table_done = 0;
    for (genvar i = 8; i < 16; i++) assign csr[i] = 0;
`endif
endmodule
