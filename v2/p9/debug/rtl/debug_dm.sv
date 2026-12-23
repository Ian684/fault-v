`timescale 1ns/1ps
// Debug module (RISC-V debug specification 0.13.2) for one hart: abstract access to the 32 registers, a program buffer of 4 words with
// an implicit ebreak, system bus access of 8, 16 and 32 bits, halt on reset. data0 is CSR 0x7b4 of the hart in debug mode.
module debug_dm (
    input  logic        clk, rst,                 // rst: power-on reset, not the reset that this module asks for
    input  logic        dmi_valid, dmi_write,
    input  logic [6:0]  dmi_addr,
    input  logic [31:0] dmi_wdata,
    output logic [31:0] dmi_rdata,                // same cycle
    output logic        ndmreset,
    input  logic        hart_rst,
    output logic        haltreq, resumereq, resethaltreq, go, go_first,
    input  logic        dbg_mode, resumed, run_done, run_failed,
    input  logic [2:0]  insn_index,
    output logic [31:0] insn,
    input  logic        data0_we,
    input  logic [31:0] data0_wdata,
    output logic [31:0] data0,
    output logic        sb_valid, sb_write,
    output logic [1:0]  sb_size,
    output logic [31:0] sb_addr, sb_wdata,        // sb_wdata: not shifted to its byte lane
    input  logic        sb_done,
    input  logic [31:0] sb_rdata,                 // shifted down to bit 0
    input  logic [2:0]  sb_error
);
    logic dmactive, resumeack, havereset, busy, transfer, to_reg, postexec, autoexec;
    logic [2:0] cmderr;
    logic [4:0] regno;
    logic [31:0] progbuf [4];
    logic sb_busyerror, sb_onaddr, sb_ondata, sb_auto;
    logic [2:0] sb_err;
    logic [31:0] sbdata0;
    wire wr = dmi_valid && dmi_write && dmactive, rd = dmi_valid && !dmi_write && dmactive;
    wire cmd_write = wr && dmi_addr == 7'h17, data_access = dmi_valid && dmactive && dmi_addr == 7'h04;
    wire [31:0] w = dmi_wdata;
    logic [31:0] command;
    wire run_command = cmderr == 0 && !busy && (cmd_write || (data_access && autoexec));
    wire [31:0] cmd = cmd_write ? w : command;
    wire cmd_ok = cmd[31:24] == 0 && !cmd[19] && (!cmd[17] || (cmd[22:20] == 2 && cmd[15:5] == 11'h080));
    wire busy_access = busy && dmi_valid && dmactive &&
                       (dmi_addr == 7'h04 || (dmi_write && (dmi_addr inside {7'h16, 7'h17, 7'h18})) || dmi_addr[6:2] == 5'h08);
    wire sb_start_a = wr && dmi_addr == 7'h39 && sb_onaddr, sb_start_w = wr && dmi_addr == 7'h3c, sb_start_r = rd && dmi_addr == 7'h3c && sb_ondata;
    wire sb_touch = (wr || rd) && (dmi_addr == 7'h39 || dmi_addr == 7'h3c);
    wire sb_ok = !sb_valid && sb_err == 0 && !sb_busyerror;
    wire [1:0] low = sb_start_a ? w[1:0] : sb_addr[1:0];
    wire sb_misaligned = (sb_size == 2 && low != 0) || (sb_size == 1 && low[0]);
    assign go_first = transfer;
    always_ff @(posedge clk) begin
        go <= 0;
        if (hart_rst) havereset <= 1;
        else if (wr && dmi_addr == 7'h10 && w[28]) havereset <= 0;
        if (rst || (dmi_valid && dmi_write && dmi_addr == 7'h10 && !w[0])) begin
            dmactive <= 0; haltreq <= 0; resumereq <= 0; resethaltreq <= 0; ndmreset <= 0; resumeack <= 0; busy <= 0; cmderr <= 0;
            transfer <= 0; to_reg <= 0; postexec <= 0; regno <= 0; autoexec <= 0; data0 <= 0; command <= 0;
            sb_valid <= 0; sb_write <= 0; sb_size <= 2; sb_addr <= 0; sbdata0 <= 0; sb_busyerror <= 0; sb_onaddr <= 0; sb_ondata <= 0; sb_auto <= 0; sb_err <= 0;
            for (int i = 0; i < 4; i++) progbuf[i] <= 0;
            if (rst) havereset <= 1;
        end else begin
            if (dmi_valid && dmi_write && dmi_addr == 7'h10) begin
                dmactive <= 1; haltreq <= w[31]; ndmreset <= w[1];
                if (w[30] && !w[31]) begin resumeack <= 0; resumereq <= dbg_mode; end
                if (w[2]) resethaltreq <= 0; else if (w[3]) resethaltreq <= 1;
            end
            if (resumed) begin resumeack <= 1; resumereq <= 0; end
            // abstract commands
            if (busy_access) begin if (cmderr == 0) cmderr <= 1; end
            else begin
                if (wr && dmi_addr == 7'h16) cmderr <= cmderr & ~w[10:8];
                if (wr && dmi_addr == 7'h18) autoexec <= w[0];
                if (wr && dmi_addr[6:2] == 5'h08) progbuf[dmi_addr[1:0]] <= w;
                if (wr && dmi_addr == 7'h04) data0 <= w;
                if (run_command) begin
                    command <= cmd; transfer <= cmd[17]; to_reg <= cmd[16]; postexec <= cmd[18]; regno <= cmd[4:0];
                    if (!cmd_ok) cmderr <= 2;
                    else if (!dbg_mode) cmderr <= 4;
                    else if (cmd[17] || cmd[18]) begin busy <= 1; go <= 1; end
                end
            end
            if (data0_we) data0 <= data0_wdata;
            if (busy && (run_done || hart_rst)) begin busy <= 0; if ((run_failed || hart_rst) && cmderr == 0) cmderr <= 3; end
            // system bus
            if (wr && dmi_addr == 7'h38) begin
                {sb_onaddr, sb_size, sb_auto, sb_ondata} <= {w[20], w[18:17] | {2{w[19]}}, w[16], w[15]};
                if (w[22]) sb_busyerror <= 0;
                sb_err <= sb_err & ~w[14:12];
            end
            if (sb_touch && sb_valid) sb_busyerror <= 1;
            else if (sb_ok) begin
                if (wr && dmi_addr == 7'h39) sb_addr <= w;
                if (wr && dmi_addr == 7'h3c) sbdata0 <= w;
                if (sb_start_a || sb_start_w || sb_start_r) begin
                    if (sb_size == 3) sb_err <= 4;
                    else if (sb_misaligned) sb_err <= 3;
                    else begin sb_valid <= 1; sb_write <= sb_start_w; end
                end
            end
            if (sb_valid && sb_done) begin
                sb_valid <= 0;
                if (sb_error != 0) sb_err <= sb_error;
                else begin
                    if (!sb_write) sbdata0 <= sb_rdata;
                    if (sb_auto) sb_addr <= sb_addr + (32'd1 << sb_size);
                end
            end
        end
    end
    assign sb_wdata = sbdata0;
    always_comb begin
        case (insn_index)
            0: insn = to_reg ? {12'h7b4, 5'd0, 3'b010, regno, 7'h73} : {12'h7b4, regno, 3'b001, 5'd0, 7'h73};   // csrr rd, data0 / csrw data0, rs
            1, 2, 3, 4: insn = postexec ? progbuf[2'(insn_index - 3'd1)] : 32'h00100073;
            default: insn = 32'h00100073;
        endcase
        case (dmi_addr)
            7'h04: dmi_rdata = data0;
            7'h10: dmi_rdata = {30'b0, ndmreset, dmactive};
            7'h11: dmi_rdata = {9'b0, 1'b1, 2'b0, {2{havereset}}, {2{resumeack}}, 2'b0, {2{hart_rst}}, {2{!dbg_mode && !hart_rst}}, {2{dbg_mode && !hart_rst}}, 1'b1, 1'b0, 1'b1, 1'b0, 4'd2};
            7'h12: dmi_rdata = {8'b0, 4'd1, 4'b0, 4'd1, 12'h7b4};
            7'h16: dmi_rdata = {3'b0, 5'd4, 11'b0, busy, 1'b0, cmderr, 4'b0, 4'd1};
            7'h17: dmi_rdata = 0;
            7'h18: dmi_rdata = {31'b0, autoexec};
            7'h20, 7'h21, 7'h22, 7'h23: dmi_rdata = progbuf[dmi_addr[1:0]];
            7'h38: dmi_rdata = {3'd1, 6'b0, sb_busyerror, sb_valid, sb_onaddr, 1'b0, sb_size, sb_auto, sb_ondata, sb_err, 7'd32, 5'b00111};
            7'h39: dmi_rdata = sb_addr;
            7'h3c: dmi_rdata = sbdata0;
            7'h40: dmi_rdata = {31'b0, dbg_mode && !hart_rst};
            default: dmi_rdata = 0;
        endcase
    end
endmodule
