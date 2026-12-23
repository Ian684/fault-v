// Bench wrapper: the SoC of the debug variant with the bus settings of the FPGA and ASIC builds, and the signals that the checks need.
module dbg_top (
    input  logic clk, rst, boot_valid, input logic [31:0] boot_addr, boot_wdata, output logic boot_ready,
    input  logic tck, tms, tdi, trst_n, output logic tdo,
    input  logic uart_rx, output logic uart_tx,
    output logic halted, dbg_mode, dbg_run, haltreq, mem_pending, retire, trap, rd_we, priv_m, store, st_mem, ndmreset,
    output logic [4:0] state, rd, output logic [31:0] pc, epc, cause, rd_data, insn, maddr, st_addr, st_data, output logic [3:0] st_strb,
    output logic [31:0] mepc, mcause, mtval, mstatus
);
    import fault_v_pkg::*;
    logic [31:0] program_status, fault_pc, fault_addr, fetch_pc, trap_cause, sout_data, retire_pc; logic [3:0] gpio_out; halt_cause_t halt_cause;
    logic sin_ready, sout_valid, trap_seen, seq_busy; cpu_state_t st;
    fault_v_soc #(.CPU_REQ_REG(1), .CPU_REQ_DEC(1), .UART_CLKS_PER_BIT(16)) dut(.clk, .rst, .boot_valid, .boot_addr, .boot_wdata, .boot_wstrb(4'hf), .boot_ready,
        .gpio_in(2'd0), .gpio_out, .uart_tx, .uart_rx, .program_status, .halted, .halt_cause, .fault_pc, .fault_addr, .pc(fetch_pc), .state(st),
        .retire_valid(retire), .retire_rd_we(rd_we), .retire_pc, .retire_instruction(insn), .retire_rd_data(rd_data), .retire_rd_addr(rd),
        .sin_valid(1'b0), .sin_data(32'd0), .sin_ready, .sout_valid, .sout_data, .trap_seen, .trap_cause, .seq_busy, .tck, .tms, .tdi, .trst_n, .tdo);
    assign state = st, mem_pending = dut.u_cpu.mem_pending, dbg_mode = dut.dbg_mode, dbg_run = dut.u_cpu.dbg_run, haltreq = dut.dbg_haltreq, ndmreset = dut.ndmreset;
    assign trap = dut.u_cpu.trap, pc = retire_pc, epc = dut.u_cpu.event_pc, cause = dut.u_cpu.cause, maddr = dut.u_cpu.aluout, priv_m = dut.u_cpu.priv_m;
    assign store = dut.k_req_valid && dut.k_req_ready && dut.k_req_write && !dbg_mode;
    assign st_mem = (retire && (dut.u_cpu.instr_class == IC_LOAD || dut.u_cpu.instr_class == IC_STORE)) || (trap && !cause[31] && cause[3:0] >= 4 && cause[3:0] <= 7);
    assign st_addr = dut.k_req_addr, st_data = dut.k_req_wdata, st_strb = dut.k_req_wstrb;
    assign mepc = dut.u_cpu.u_csr.mepc, mcause = dut.u_cpu.u_csr.mcause, mtval = dut.u_cpu.u_csr.mtval, mstatus = dut.u_cpu.u_csr.mstatus;
endmodule
