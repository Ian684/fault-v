`timescale 1ns/1ps
// H2T-2 divider unit test: corner operands x all four ops, then N random pairs (biased toward small, negative and
// boundary values). Reference follows the RISC-V M rules directly (divide by zero, INT_MIN / -1), independent of the
// restoring algorithm. Also bounds the latency.
module tb_div;
    logic clk = 0, rst = 1, start = 0, busy, done;
    logic [1:0] op;
    logic [31:0] a, b, result;
    h2t_div dut(.*);
    always #5 clk = !clk;
    function automatic logic [31:0] ref_div(input logic [1:0] o, input logic [31:0] x, input logic [31:0] y);
        logic signed [31:0] sx, sy;
        sx = x; sy = y;
        if (y == 0) return o[1] ? x : 32'hffff_ffff;
        if (!o[0] && x == 32'h8000_0000 && y == 32'hffff_ffff) return o[1] ? 0 : 32'h8000_0000;
        case (o)
            2'd0: return sx / sy;
            2'd1: return x / y;
            2'd2: return sx % sy;
            default: return x % y;
        endcase
    endfunction
    function automatic logic [31:0] pick(input int k);
        logic [31:0] r;
        r = $urandom;
        case (k % 6)
            0: return r;
            1: return r & 32'hff;
            2: return -(r & 32'hff);
            3: return {1'b1, 31'b0} | (r & 32'hf);
            4: return 32'h7fff_fff0 | (r & 32'hf);
            default: return r >> (r[4:0]);
        endcase
    endfunction
    int errors = 0, count = 0, maxlat = 0, n;
    task automatic one(input logic [1:0] o, input logic [31:0] x, input logic [31:0] y);
        int lat;
        @(negedge clk); op = o; a = x; b = y; start = 1;
        @(negedge clk); start = 0; lat = 1;
        while (!done) begin @(negedge clk); lat++; end
        if (result !== ref_div(o, x, y)) begin
            errors++;
            if (errors < 10) $display("MISMATCH op=%0d a=%h b=%h got=%h want=%h", o, x, y, result, ref_div(o, x, y));
        end
        if (lat > maxlat) maxlat = lat;
        count++;
    endtask
    logic [31:0] corner [12] = '{0, 1, 2, 3, 32'hffff_ffff, 32'hffff_fffe, 32'h8000_0000, 32'h8000_0001,
                                 32'h7fff_ffff, 32'h7fff_fffe, 32'h0001_0000, 32'hdead_beef};
    initial begin
        int fd;
        fd = $fopen("div_n.txt", "r");                  // random-pair count (xsim.bat splits "+N=..." at "=")
        if (fd == 0 || $fscanf(fd, "%d", n) != 1) n = 200000;
        repeat (3) @(negedge clk); rst = 0;
        foreach (corner[i]) foreach (corner[j]) for (int o = 0; o < 4; o++) one(o, corner[i], corner[j]);
        for (int k = 0; k < n; k++) one($urandom % 4, pick(k), pick(k / 6 + k));
        $display("DIVTEST count=%0d errors=%0d max_latency=%0d", count, errors, maxlat);
        $finish;
    end
endmodule
