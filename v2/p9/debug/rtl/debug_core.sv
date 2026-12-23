`timescale 1ns/1ps
// Hart side of the debug support (P9 debug variant of H2T, RISC-V debug specification 0.13.2).
// Debug mode is entered only between instructions: at the fetch of an instruction that has not started, at an ebreak in place of its
// exception, before a data access that a trigger watches, or from the H2T halt state. In debug mode the core executes the
// instructions of the debug module (fetch input `insn`); an ebreak or an exception ends such a run.
module debug_core (
    input  logic        clk, rst,
    // debug module
    input  logic        haltreq, resumereq, resethaltreq, go,
    output logic        dbg_mode, dbg_run,        // in debug mode / executing the instructions of the debug module
    output logic        resumed, run_done, run_failed,
    // control
    input  logic        fetch_idle,               // ST_FETCH without a request under way
    input  logic        at_ebreak, at_wfi, at_halted, at_mem_check, is_store,
    input  logic        instr_done, trap, halt_event, priv_m,
    input  logic [31:0] pc, mem_addr,             // pc: of the instruction under way or, between two, of the next one
    output logic        enter, resume, start_run, step_irq_off, wake_now,
    output logic [31:0] dpc,
    output logic        dcsr_prv_m,
    // CSRs 0x7a0-0x7a4 and 0x7b0-0x7b4
    input  logic [11:0] csr_addr,
    input  logic        csr_we,
    input  logic [31:0] csr_wdata,
    output logic        csr_hit,
    output logic [31:0] csr_rdata,
    output logic        data0_we,
    input  logic [31:0] data0
);
    logic ebreakm, ebreaku, stepie, step, moved, rst_halt, tsel;
    logic [2:0] cause;
    logic [31:0] dscratch0, tdata2 [2];
    logic [4:0] tctl [2];                         // {m, u, execute, store, load}; every trigger has dmode = 1 and action = 1
    logic [1:0] here, exec_hit, data_hit;
    for (genvar i = 0; i < 2; i++) begin : g_trigger
        assign here[i] = priv_m ? tctl[i][4] : tctl[i][3];
        assign exec_hit[i] = here[i] && tctl[i][2] && pc == tdata2[i];
        assign data_hit[i] = here[i] && (is_store ? tctl[i][1] : tctl[i][0]) && mem_addr == tdata2[i];
    end
    wire stepped = step && moved;
    wire by_ebreak = at_ebreak && (priv_m ? ebreakm : ebreaku);
    wire by_exec = fetch_idle && |exec_hit;
    wire by_data = at_mem_check && |data_hit;
    wire by_request = (fetch_idle && (haltreq || rst_halt || stepped)) || (at_halted && (haltreq || rst_halt || step));
    assign enter = !dbg_mode && (by_ebreak || by_exec || by_data || by_request);
    assign resume = dbg_mode && !dbg_run && resumereq && !haltreq && !go;
    assign start_run = dbg_mode && !dbg_run && go;
    assign resumed = resume;
    assign step_irq_off = step && !stepie;
    assign wake_now = at_wfi && (dbg_mode || haltreq || step);           // wfi is a nop for the debugger
    assign run_done = dbg_run && (halt_event || at_ebreak);
    assign run_failed = dbg_run && halt_event && !at_ebreak;
    always_ff @(posedge clk) begin
        if (rst) begin
            dbg_mode <= 0; dbg_run <= 0; moved <= 0; rst_halt <= resethaltreq; cause <= 0; dpc <= 0; dcsr_prv_m <= 1;
            ebreakm <= 0; ebreaku <= 0; stepie <= 0; step <= 0; dscratch0 <= 0; tsel <= 0;
            for (int i = 0; i < 2; i++) begin tctl[i] <= 0; tdata2[i] <= 0; end
        end else begin
            if (!dbg_mode && (instr_done || trap)) moved <= 1;
            if (enter) begin
                dbg_mode <= 1; rst_halt <= 0; dcsr_prv_m <= priv_m;
                dpc <= pc;
                cause <= by_exec || by_data ? 3'd2 : by_ebreak ? 3'd1 : rst_halt ? 3'd5 : haltreq ? 3'd3 : 3'd4;
            end
            if (resume) begin dbg_mode <= 0; moved <= 0; end
            if (start_run) dbg_run <= 1; else if (run_done) dbg_run <= 0;
            if (csr_we && dbg_mode) case (csr_addr)
                // address match "equal", before the instruction, action debug mode; anything else switches the trigger off
                12'h7a1: tctl[tsel] <= csr_wdata[31:27] == 5'b00101 && csr_wdata[19:7] == 13'h020 ? {csr_wdata[6], csr_wdata[3:0]} : 5'd0;
                12'h7a2: tdata2[tsel] <= csr_wdata;
                12'h7b0: begin {ebreakm, ebreaku, stepie, step} <= {csr_wdata[15], csr_wdata[12:11], csr_wdata[2]};
                               if (csr_wdata[1:0] == 3 || csr_wdata[1:0] == 0) dcsr_prv_m <= csr_wdata[0]; end
                12'h7b1: dpc <= {csr_wdata[31:2], 2'b00};
                12'h7b2: dscratch0 <= csr_wdata;
                default: ;
            endcase
            if (csr_we && csr_addr == 12'h7a0) tsel <= csr_wdata == 1;
        end
    end
    assign data0_we = csr_we && dbg_mode && csr_addr == 12'h7b4;
    always_comb begin
        csr_hit = csr_addr[11:4] == 8'h7a ? csr_addr[3:0] <= 4 : csr_addr[11:4] == 8'h7b && dbg_mode && (csr_addr[3:0] <= 2 || csr_addr[3:0] == 4);
        case (csr_addr)
            12'h7a0: csr_rdata = {31'b0, tsel};
            12'h7a1: csr_rdata = {4'd2, 1'b1, 11'b0, 4'd1, 5'b0, tctl[tsel][4], 2'b0, tctl[tsel][3:0]};
            12'h7a2: csr_rdata = tdata2[tsel];
            12'h7a4: csr_rdata = 32'd4;                                          // tinfo: type 2 only
            12'h7b0: csr_rdata = {4'd4, 12'b0, ebreakm, 2'b0, ebreaku, stepie, 1'b1, 1'b0, cause, 3'b0, step, {2{dcsr_prv_m}}};
            12'h7b1: csr_rdata = dpc;
            12'h7b2: csr_rdata = dscratch0;
            12'h7b4: csr_rdata = data0;
            default: csr_rdata = 0;
        endcase
    end
endmodule
