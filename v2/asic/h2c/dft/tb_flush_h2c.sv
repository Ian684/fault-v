`timescale 1ns/1ps
// H2C scan-chain flush (copy of v2/asic/h2d/tb_flush.sv for fault_v_h2c_top; Wishbone inputs idle): scan_enable = 1, reset_n held high, random bits on scan_in_0..7 every cycle; the bench logs
// the inputs and scan_out_0..7 per cycle and flush_h2d.py finds each chain's length and checks every shifted bit.
module tb_flush;
    logic clk = 0;
    logic [7:0] si = 0, so;
    always #20 clk = !clk;
    fault_v_h2c_top dut(.clk(clk), .reset_n(1'b1), .uart_rx(1'b1), .gpio_in('0), .scan_enable_0(1'b1),
        .wbs_cyc_i(1'b0), .wbs_stb_i(1'b0), .wbs_we_i(1'b0), .wbs_sel_i('0), .wbs_adr_i('0), .wbs_dat_i('0),
        .scan_in_0(si[0]), .scan_in_1(si[1]), .scan_in_2(si[2]), .scan_in_3(si[3]),
        .scan_in_4(si[4]), .scan_in_5(si[5]), .scan_in_6(si[6]), .scan_in_7(si[7]),
        .scan_out_0(so[0]), .scan_out_1(so[1]), .scan_out_2(so[2]), .scan_out_3(so[3]),
        .scan_out_4(so[4]), .scan_out_5(so[5]), .scan_out_6(so[6]), .scan_out_7(so[7]));
    integer fd, t;
    initial begin
        fd = $fopen("flush.txt", "w");
        for (t = 0; t < 3800; t++) begin
            @(negedge clk);
            $fdisplay(fd, "%0d %b %b", t, si, so);    // so sampled before this cycle's edge, si applied for the next edge
            si = $urandom >> 20;                         // high bits: the low bits of $urandom have short periods
        end
        $fclose(fd);
        $display("FLUSH_DONE");
        $finish;
    end
endmodule
