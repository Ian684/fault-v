`timescale 1ns/1ps
// G4 (ADR-0019): differential test, pipelined custom_exec (DUT) vs the 1.0 custom_exec (REF, renamed custom_exec_ref).
// Same request stream to both; every response must be bit-identical (latency may differ). All 12 ops, random and
// extreme operands, random rsp_ready backpressure. Prints "ALL N CUSTOM OPS MATCH" or the first mismatch.
module tb_custom_diff;
    import fault_v_pkg::*;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1;
    logic rv, rq_d, rq_r, sv_d, sv_r, rr;
    custom_op_t op; logic [31:0] a, b, acc, res_d, res_r;
    custom_exec     dut(.clk, .rst, .req_valid(rv), .req_ready(rq_d), .req_op(op), .req_a(a), .req_b(b), .req_acc(acc),
                        .rsp_valid(sv_d), .rsp_ready(rr), .rsp_result(res_d));
    custom_exec_ref ref_(.clk, .rst, .req_valid(rv), .req_ready(rq_r), .req_op(op), .req_a(a), .req_b(b), .req_acc(acc),
                        .rsp_valid(sv_r), .rsp_ready(rr), .rsp_result(res_r));
    logic [31:0] corner [6] = '{32'h80000000, 32'h7fffffff, 32'hffffffff, 32'h0, 32'h80808080, 32'h7f7f7f7f};
    int unsigned seed = 1, n = 0, errors = 0, cyc_d = 0, cyc_r = 0;
    function automatic logic [31:0] pick();
        int k = $urandom % 10;
        case (k)
            0: return 32'h80000000; 1: return 32'h7fffffff; 2: return 32'hffffffff; 3: return 0;
            4: return 32'h80808080; 5: return 32'h7f7f7f7f; 6: return {$urandom} & 32'h001fffff;   // RQNT8-style operand
            default: return $urandom;
        endcase
    endfunction
    task automatic one(input custom_op_t o, input logic [31:0] x, y, z);
        logic [31:0] rd, rr_;
        bit got_d, got_r;
        @(negedge clk); op = o; a = x; b = y; acc = z; rv = 1;
        // both units are idle here, so both accept in the same cycle
        @(posedge clk); if (!(rq_d && rq_r)) begin $display("ERROR accept op=%0d", o); errors++; end
        @(negedge clk); rv = 0; got_d = 0; got_r = 0;
        while (!(got_d && got_r)) begin
            rr = ($urandom % 4) != 0;
            @(posedge clk);
            if (sv_d && rr && !got_d) begin rd = res_d; got_d = 1; end
            if (sv_r && rr && !got_r) begin rr_ = res_r; got_r = 1; end
            if (!got_d) cyc_d++; if (!got_r) cyc_r++;
            @(negedge clk);
        end
        rr = 0;
        n++;
        if (rd !== rr_) begin
            errors++;
            if (errors <= 5) $display("ERROR op=%0d a=%h b=%h acc=%h dut=%h ref=%h", o, x, y, z, rd, rr_);
        end
    endtask
    initial begin
        rv = 0; rr = 0; op = CUSTOM_DOT4; a = 0; b = 0; acc = 0;
        // fixed default seed (xsim does not support $urandom(seed)); the run is reproducible as is
        repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        for (int o = 0; o < 12; o++)                         // exhaustive corner set per op
            foreach (corner[i]) foreach (corner[j]) one(custom_op_t'(o), corner[i], corner[j], corner[(i + j) % 6]);
        for (int t = 0; t < 200000; t++) one(custom_op_t'($urandom % 12), pick(), pick(), pick());
        if (errors == 0) $display("ALL %0d CUSTOM OPS MATCH; busy cycles dut=%0d ref=%0d", n, cyc_d, cyc_r);
        else $display("FAILED %0d of %0d", errors, n);
        $finish;
    end
endmodule
