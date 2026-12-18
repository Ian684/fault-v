`timescale 1ns/1ps
// H2C core top: the H2 ASIC top (rtl/v1_zmmul_p/fault_v_asic_top.sv, unchanged) with the H2T SoC.
// Differences from the H2 top, all for H2T-3 (spec h2t_arch v0.3.4 §8):
//   - uart_rx also feeds the SoC's UART RX (after boot the loader is idle and the pin is the firmware's RX line);
//   - trap_seen / trap_cause are brought out for the logic analyzer (§8: halt_cause/fault_pc/fault_addr mirror the
//     last trap, trap_cause[31] tells interrupts from exceptions).
// P5: management boot and stream access share clk with the SoC (wishbone.md).
// Compile with the H2T source list (verify/h2t/run.py sources("h2t")), where fault_v_soc is rtl/h2t/fv2_soc.sv.
module fault_v_h2c_top #(parameter integer UART_CLKS_PER_BIT=217, BOOT_TIMEOUT_CLKS=25000000)(
 input logic clk,reset_n,uart_rx,
 input logic [1:0] gpio_in,
 output logic uart_tx,running,boot_error,trap_seen,
 output logic [3:0] gpio_out,
 output logic [31:0] debug_status,fault_pc,fault_addr,trap_cause,
 input logic wbs_cyc_i=0, wbs_stb_i=0, wbs_we_i=0,
 input logic [3:0] wbs_sel_i=0,
 input logic [31:0] wbs_adr_i=0, wbs_dat_i=0,
 output logic wbs_ack_o,
 output logic [31:0] wbs_dat_o
);
 logic [2:0] reset_pipe;
 always_ff @(posedge clk or negedge reset_n)
  if(!reset_n)reset_pipe<=3'b111;else reset_pipe<={reset_pipe[1:0],1'b0};
 wire system_reset=reset_pipe[2];
 wire core_reset=system_reset || !running;
 logic [1:0] gpio_meta,gpio_sync;
 always_ff @(posedge clk)if(system_reset)begin gpio_meta<=0;gpio_sync<=0;end
  else begin gpio_meta<=gpio_in;gpio_sync<=gpio_meta;end
 wire wb_owner,wb_run,soft_reset,uart_run,uart_error;
 wire boot_ready,uart_valid,wb_valid;
 wire [31:0] uart_addr,uart_data,wb_addr;
 wire [3:0] uart_strb;
 wire halted,seq_busy,sin_valid,sin_ready,sout_valid;
 wire [31:0] sin_data,sout_data;

 assign running=wb_owner ? wb_run : (uart_run && !soft_reset);
 assign boot_error=!wb_owner && !soft_reset && uart_error;
 fault_v_loader #(.CLKS_PER_BIT(UART_CLKS_PER_BIT),.TIMEOUT_CLKS(BOOT_TIMEOUT_CLKS)) u_loader(
  .clk(clk),.rst(system_reset || wb_owner || soft_reset),.rx(uart_rx),.running(uart_run),.boot_error(uart_error),
  .boot_valid(uart_valid),.boot_addr(uart_addr),.boot_wdata(uart_data),.boot_wstrb(uart_strb),
  .boot_ready(!wb_owner && boot_ready));

 fault_v_h2c_wb u_wb(
  .clk,.rst(system_reset),.wbs_cyc_i,.wbs_stb_i,.wbs_we_i,.wbs_sel_i,.wbs_adr_i,.wbs_dat_i,.wbs_ack_o,.wbs_dat_o,
  .wb_owner,.wb_run,.soft_reset,.running,.boot_error,.halted,.trap_seen,.seq_busy,
  .wb_valid,.wb_addr,.boot_ready,.sin_valid,.sin_data,.sin_ready,.sout_valid,.sout_data);

 wire [31:0] program_status;
 fault_v_pkg::halt_cause_t halt_cause;
 assign debug_status={19'b0,halt_cause,6'b0,halted,program_status[1:0]};
 fault_v_soc #(.UART_CLKS_PER_BIT(UART_CLKS_PER_BIT)) u_soc(
  .clk(clk),.rst(core_reset),.boot_valid(wb_owner ? wb_valid : uart_valid),
  .boot_addr(wb_owner ? wb_addr : uart_addr),.boot_wdata(wb_owner ? wbs_dat_i : uart_data),
  .boot_wstrb(wb_owner ? 4'hf : uart_strb),.boot_ready(boot_ready),.gpio_in(gpio_sync),.gpio_out(gpio_out),.uart_tx(uart_tx),
  .uart_rx(uart_rx),.sin_valid,.sin_data,.sin_ready,.sout_valid,.sout_data,.seq_busy,
  .trap_seen(trap_seen),.trap_cause(trap_cause),
  .halted(halted),.halt_cause(halt_cause),.program_status(program_status),.fault_pc(fault_pc),.fault_addr(fault_addr),
  .pc(),.state(),.retire_valid(),.retire_rd_we(),.retire_pc(),.retire_instruction(),.retire_rd_data(),.retire_rd_addr());
endmodule

// Kept with the top so standalone H2C source lists also include the bridge.
module fault_v_h2c_wb(
    input logic clk, rst, wbs_cyc_i, wbs_stb_i, wbs_we_i,
    input logic [3:0] wbs_sel_i,
    input logic [31:0] wbs_adr_i, wbs_dat_i,
    output logic wbs_ack_o,
    output logic [31:0] wbs_dat_o,
    output logic wb_owner, wb_run, soft_reset, wb_valid,
    output logic [31:0] wb_addr,
    input logic boot_ready, running, boot_error, halted, trap_seen, seq_busy,
    output logic sin_valid,
    output logic [31:0] sin_data,
    input logic sin_ready, sout_valid,
    input logic [31:0] sout_data
);
    localparam logic [31:0] CTRL = 32'h30000000, STATUS = CTRL+4,
        LOAD_ADDR = CTRL+8, LOAD_DATA = CTRL+12, STREAM_IN = CTRL+16,
        STREAM_OUT = CTRL+20, LEVEL = CTRL+24, ID = CTRL+28;

    logic ack, error, overflow;
    logic [31:0] fifo [0:3];
    logic [1:0] head, tail;
    logic [2:0] count;
    wire request = wbs_cyc_i && wbs_stb_i && !rst;
    assign wbs_ack_o = request && ack;
    wire accept = request && !ack;
    wire held = wb_owner && !wb_run;
    wire drain = sin_valid && sin_ready;
    function automatic logic loadable(input logic [31:0] a);
        return a[1:0] == 0 && (a < 32'h00004000 ||
               (a >= 32'h10000000 && a < 32'h10004000));
    endfunction

    logic legal;
    logic [31:0] result;
    always_comb begin
        legal = 0;
        result = 0;
        if (wbs_sel_i == 4'hf) begin
            case (wbs_adr_i)
                CTRL: begin
                    legal = !wbs_we_i || wbs_dat_i == 0 || wbs_dat_i == 1 ||
                            (wbs_dat_i == 3 && wb_owner) || wbs_dat_i == 4 || wbs_dat_i == 5;
                    result = {30'b0, wb_run, wb_owner};
                end
                STATUS: begin
                    legal = !wbs_we_i || (wbs_dat_i & ~32'h30) == 0;
                    result = {25'b0, seq_busy, overflow, error, trap_seen, halted, boot_error, running};
                end
                LOAD_ADDR: begin
                    legal = !wbs_we_i || (held && loadable(wbs_dat_i));
                    result = wb_addr;
                end
                LOAD_DATA: legal = wbs_we_i && held && loadable(wb_addr) && boot_ready;
                STREAM_IN: legal = wbs_we_i && running && (!sin_valid || drain);
                STREAM_OUT: begin
                    legal = !wbs_we_i && count != 0;
                    result = fifo[head];
                end
                LEVEL: begin
                    legal = !wbs_we_i;
                    result = {21'b0, count, 7'b0, sin_valid};
                end
                ID: begin
                    legal = !wbs_we_i;
                    result = 32'h46563201;
                end
                default: legal = 0;
            endcase
        end
    end

    wire transfer = accept && legal;
    wire write_reg = transfer && wbs_we_i;
    assign wb_valid = write_reg && wbs_adr_i == LOAD_DATA;
    wire pop = transfer && wbs_adr_i == STREAM_OUT;
    wire push = running && sout_valid && (count < 4 || pop);
    wire clear_flags = write_reg && wbs_adr_i == STATUS;

    always_ff @(posedge clk) begin
        if (rst) begin
            ack <= 0;
            wbs_dat_o <= 0;
            wb_owner <= 0;
            wb_run <= 0;
            soft_reset <= 0;
            wb_addr <= 0;
            error <= 0;
        end else begin
            // Commit once at acceptance. Skip the edge where the master samples ACK.
            ack <= accept;
            wbs_dat_o <= transfer && !wbs_we_i ? result : 0;
            soft_reset <= 0;
            if (accept && !legal) error <= 1;
            else if (clear_flags && wbs_dat_i[4]) error <= 0;
            if (write_reg && wbs_adr_i == CTRL) begin
                wb_owner <= wbs_dat_i[0];
                wb_run <= wbs_dat_i[1];
                soft_reset <= wbs_dat_i[2];
                if (wbs_dat_i[2] || wb_owner != wbs_dat_i[0]) wb_addr <= 0;
            end
            if (write_reg && wbs_adr_i == LOAD_ADDR) wb_addr <= wbs_dat_i;
            if (wb_valid) wb_addr <= wb_addr + 4;
        end
    end

    always_ff @(posedge clk) begin
        if (rst || !running) begin
            sin_valid <= 0;
            head <= 0;
            tail <= 0;
            count <= 0;
            overflow <= 0;
        end else begin
            if (write_reg && wbs_adr_i == STREAM_IN) begin
                sin_data <= wbs_dat_i;
                sin_valid <= 1;
            end else if (drain) sin_valid <= 0;

            if (sout_valid && !push) overflow <= 1;
            else if (clear_flags && wbs_dat_i[5]) overflow <= 0;
            if (push) begin
                fifo[tail] <= sout_data;
                tail <= tail + 1'b1;
            end
            if (pop) head <= head + 1'b1;
            count <= count + push - pop;
        end
    end
endmodule
