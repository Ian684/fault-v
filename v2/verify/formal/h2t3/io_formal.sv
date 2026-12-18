`timescale 1ns/1ps
// Replace only the receiver. Free byte events include back-to-back arrivals.
module fault_v_uart_rx #(parameter integer CLKS_PER_BIT=217)(
    input logic clk,rst,rx, output wire valid,frame_error, output wire [7:0] data);
    assign valid = io_formal.rx_byte_valid;
    assign data = io_formal.rx_byte;
    assign frame_error = 0;
endmodule

module io_formal(input logic clk, reset, req_valid, req_write, rsp_ready,
                 input logic [31:0] req_addr, req_wdata, input logic [3:0] req_wstrb,
                 input logic [1:0] gpio_in, input logic rx_byte_valid, input logic [7:0] rx_byte);
    logic started = 0;
    wire rst = !started || reset;
    wire req_ready, rsp_valid, rsp_err, uart_tx, tx_idle, rx_valid;
    wire [31:0] rsp_data;
    wire [3:0] gpio_out;
    wire [1:0] gpio_chg;
    fault_v_io dut(.uart_rx(1'b1), .*);

    wire accepted = req_valid && req_ready;
    wire write_word = accepted && req_write && (&req_wstrb);
    wire pop = write_word && req_addr == 32'h20000108;
    wire clear = write_word && req_addr == 32'h20000208;
    logic valid, overrun, read_rx;
    logic [7:0] held, read_byte;
    logic [3:0] history;
    logic [1:0] flags, previous;
    always_ff @(posedge clk) begin
        started <= 1;
        if (rst) begin
            valid <= 0;
            overrun <= 0;
            held <= 0;
            read_rx <= 0;
            history <= 0;
            previous <= 0;
            flags <= 0;
        end else begin
            // Q1 (§6.3, §8): a read snapshots pre-edge data and never pops.
            read_rx <= accepted && !req_write && req_addr == 32'h20000108;
            read_byte <= valid ? held : 0;
            valid <= rx_byte_valid || (valid && !pop);
            // Q2 (§8): drop on full, except pop + arrival takes the new byte.
            overrun <= !pop && (overrun || (valid && rx_byte_valid));
            if (rx_byte_valid && (!valid || pop)) held <= rx_byte;

            // Q3 (§6.3): compare consecutive synchronized samples. Set wins.
            previous <= dut.g_sync;
            history <= {history[2:0],1'b1};
            for (int i=0; i<2; i++) begin
                if (history[2] && dut.g_sync[i] != previous[i]) flags[i] <= 1;
                else if (clear && req_wdata[i]) flags[i] <= 0;
            end
        end
        if (started) begin
            assert (rx_valid == valid); // Q1
            if (read_rx) assert (rsp_valid && !rsp_err && rsp_data == {24'b0,read_byte});
            assert (dut.rx_ovr == overrun && dut.rx_hold == held); // Q2
            Q3: assert (gpio_chg == flags);
            // Q4 (§6.3): check results of reset and all three filling edges.
            if (!history[3]) assert (gpio_chg == 0);
        end
    end
endmodule
