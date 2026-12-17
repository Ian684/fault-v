`timescale 1ns/1ps
// Replace only the CPU bus master. Both builds exercise the same SoC decode,
// registered MMIO pulses, sequencer, engine, certificate unit and SRAMs.
module fixture #(parameter bit CERT = 1) (input logic clk, output bit finished);
    logic rst = 1, valid = 0, wr;
    logic [31:0] addr, data, value;
    logic error;
    bit ok, saw_edge, wrote, cert_write;
    fault_v_soc #(.SEQ_CERT(CERT), .SEQ_CSCHEME(1)) dut(
        .clk, .rst, .boot_valid(1'b0), .boot_addr('0), .boot_wdata('0),
        .boot_wstrb('0), .gpio_in('0), .sin_valid(1'b0), .sin_data('0));

    task automatic reset_dut;
        rst = 1;
        repeat (3) @(negedge clk);
        rst = 0;
        ok = 1;
    endtask

    // Enter and return on falling edges. Capture the response before consumption.
    task automatic access_bus(input bit write_en, input int off, d);
        addr = 32'h20001000 + off;
        data = d;
        wr = write_en;
        valid = 1;
        do @(posedge clk); while (dut.dmem_req_ready !== 1);
        @(negedge clk);
        valid = 0;
        while (dut.dmem_rsp_valid !== 1) @(negedge clk);
        error = dut.dmem_rsp_err;
        value = dut.dmem_rsp_data;
        @(negedge clk);
    endtask

    task automatic store(input int off, d);
        access_bus(1, off, d);
        if (error !== 0) $fatal(1, "unexpected store error %h", off);
    endtask

    task automatic check_flags(input int expected);
        access_bus(0, 'h8c0, 0);
        if (error !== 0 || value !== expected) ok = 0;
    endtask

    task automatic command(input int d);
        store('h400, d);
        while (dut.seq_busy !== 0) @(negedge clk);
    endtask

    task automatic report_case(input int id);
        if (ok) $display("CASE %0d PASS", id);
        else $display("CASE %0d FAIL", id);
    endtask

    task automatic ring0(input int base, size);
        store(0, base); store(4, size); store(8, 4);
    endtask

    task automatic dense(input int groups);
        store('h120, 2); store('h124, 0); store('h128, (groups << 16) | 1);
        store('h12c, 64); store('h130, 4); store('h134, 80);
        store('h138, 0); store('h13c, (96 << 16) | 100);
    endtask

    task automatic table_zero(input int a);
        store('h408, a); store('h40c, 0);
    endtask

    task automatic full_head(input int groups);
        reset_dut();
        // T=32, H=16, K=10. Zero tables and operands give tied classes.
        for (int j = 0; j < 16; j++) begin
            table_zero('hc000 + 128*j);
            for (int f = 0; f < 32; f++) table_zero('h8000 + 128*j + f);
        end
        for (int k = 0; k < 10; k++) begin
            table_zero('h4000 + 128*k);
            for (int j = 0; j < 16; j++) table_zero(128*k + j);
        end
        ring0(0, 32);
        store(16, 32); store(20, 80); store(24, 4); // zero operands via EPOCH
        store('h100, 'hb03); store('h104, 'h10020); store('h108, 'h200010);
        store('h10c, 32); store('h110, 0); store('h114, 64);
        store('h118, 1); store('h11c, 96);
        dense(groups);
        command(0);
        store('h400, 'h200000);
    endtask

    task automatic cancel_edge;
        full_head(4);
        // Fire the MMIO store on the last CDRAIN edge. Its registered pulse
        // must land exactly in the one-cycle S_DENSE fallback launch.
        while (!(dut.u_seq.st == dut.u_seq.S_CDRAIN && dut.u_seq.c_steps == 16 &&
                 dut.u_seq.c_idle)) @(negedge clk);
        access_bus(1, 'h404, 0);
        if (error !== 0 || !saw_edge) $fatal(1, "missed fallback edge");
        while (dut.seq_busy !== 0) @(negedge clk);
        access_bus(0, 'h80c, 0);
        $display("cancel status=%h jobs=%d", value, dut.u_seq.cnt_jobs);
        ok = !error && !dut.s_err && value[6:4] === 3'b001 && value[0] === 1 &&
             dut.u_seq.cnt_jobs === 1;
        report_case(4);
    endtask

    task automatic busy_config;
        reset_dut();
        ring0(0, 32);
        store('h400, 0);
        if (dut.seq_busy !== 1) $fatal(1, "expected busy");
        access_bus(1, 0, 99);
        $display("busy config error=%b base=%d", error, dut.u_seq.r_base[0]);
        ok = error === 1 && dut.u_seq.r_base[0] === 0;
        while (dut.seq_busy !== 0) @(negedge clk);
        store(0, 99);
        if (dut.u_seq.r_base[0] !== 99) ok = 0;
        report_case(5);
    endtask

    task automatic fallback_error;
        full_head(0); // FC2 LENGTH
        while (dut.seq_busy !== 0) @(negedge clk);
        if (dut.s_err !== 1 || dut.u_seq.eng_cause_r !== 1 || dut.u_seq.cnt_jobs !== 2)
            $fatal(1, "expected failed FC2");
        if (dut.u_seq.fb_pending !== 0) ok = 0;
        dense(4);
        command(0);
        if (dut.u_seq.fb_pending !== 0) ok = 0;
        command('h210000);
        access_bus(0, 'h80c, 0);
        $display("post-EPOCH dense status=%h", value);
        if (error !== 0 || dut.s_err !== 0 || value[6] !== 0 || value[0] !== 0 ||
            dut.u_seq.cnt_jobs !== 3) ok = 0;
        report_case(6);
    endtask

    task automatic physical_map;
        reset_dut();
        check_flags(0);
        ring0(5120, 1);
        command(0);
        $display("word 5120 accepted=%b error=%b", wrote, dut.s_err);
        if (wrote || dut.s_err !== 1) ok = 0;
        check_flags(2);
        ring0(8192, 1); // would alias DMEM word zero at AW=13
        command(0);
        if (wrote || dut.s_err !== 1) ok = 0;
        check_flags(2);
        ring0(5119, 1);
        command(0);
        if (!wrote || dut.s_err !== 0) ok = 0;
        check_flags(3);
        // Unmapped W1C on H2. Keep running to check the engine path too.
        access_bus(1, 'h410, 1);
        if (error !== 0) ok = 0;
        check_flags(2);
        access_bus(1, 'h410, 2);
        if (error !== 0) ok = 0;
        check_flags(0);
        dense(4);
        store('h12c, 8192);
        command('h210000);
        if (dut.s_err !== 1 || dut.u_seq.eng_cause_r !== 2) ok = 0;
        check_flags(2);
        // Coincident W1C on the last fill cycle must lose to completion.
        store('h400, 0);
        while (!(dut.u_seq.st == dut.u_seq.S_FILL && dut.u_seq.fr == 4)) @(negedge clk);
        access_bus(1, 'h410, 3);
        if (error !== 0) ok = 0;
        check_flags(1);
        access_bus(1, 'h410, 1);
        check_flags(0);
        command('h300000); // RELEASE never raises busy
        check_flags(1);
        access_bus(1, 'h410, 1);
        check_flags(0);
        store('h100, 0);
        command('h200000); // CONV with n_end == hi + 1
        check_flags(1);
        access_bus(1, 'h410, 1);
        command('h100001);
        check_flags(1);
        // Second ring is reached after the command response. Clear both
        // flags on the exact cycle the first invalid write is presented.
        store(16, 5120); store(20, 1); store(24, 4);
        store('h400, 0);
        while (!(dut.u_seq.st == dut.u_seq.S_FILL && dut.u_seq.fr == 1)) @(negedge clk);
        access_bus(1, 'h410, 3);
        if (error !== 0) ok = 0;
        check_flags(2);
        rst = 1;
        repeat (3) @(negedge clk);
        rst = 0;
        check_flags(0);
        report_case(7);
    endtask

    task automatic layer_reset;
        reset_dut();
        for (int f = 0; f < 64; f++) store('h100 + 4*f, -1);
        reset_dut();
        for (int e = 0; e < 8; e++) begin
            if ({dut.u_seq.l_valid[e], dut.u_seq.l_kind[e], dut.u_seq.l_in[e], dut.u_seq.l_out[e],
                 dut.u_seq.l_relu[e], dut.u_seq.l_rq[e], dut.u_seq.l_mode[e], dut.u_seq.l_next[e],
                 dut.u_seq.l_k[e], dut.u_seq.l_s[e], dut.u_seq.l_cout[e], dut.u_seq.l_g[e],
                 dut.u_seq.l_w[e], dut.u_seq.l_as[e], dut.u_seq.l_bias[e], dut.u_seq.l_m[e],
                 dut.u_seq.l_sh[e], dut.u_seq.l_outbuf[e], dut.u_seq.l_inbuf[e]} !== '0) ok = 0;
        end
        store('h100, 2);
        if (dut.u_seq.l_valid[0] !== 1 || dut.u_seq.l_g[0] !== 0) ok = 0;
        $display("partial groups=%h", dut.u_seq.l_g[0]);
        report_case(8);
    endtask

    task automatic no_cert;
        reset_dut();
        access_bus(1, 'h408, 'h1234);
        ok = error === 1 && dut.s_cert_addr === 0;
        access_bus(1, 'h40c, 5);
        $display("no CERT latch=%h data error=%b", dut.s_cert_addr, error);
        if (error !== 1 || cert_write) ok = 0;
        report_case(10);
    endtask

    always @(posedge clk) begin
        if (rst) begin saw_edge <= 0; wrote <= 0; cert_write <= 0; end
        else begin
            if (dut.s_cancel && dut.u_seq.st == dut.u_seq.S_DENSE && dut.u_seq.fb_pending) saw_edge <= 1;
            if (dut.e_w_fire) wrote <= 1;
            if (dut.s_cert_we) cert_write <= 1;
        end
    end
    initial begin
        force dut.dmem_req_valid = valid;
        force dut.dmem_req_write = wr;
        force dut.dmem_req_addr = addr;
        force dut.dmem_req_wdata = data;
        force dut.dmem_req_wstrb = 4'hf;
        force dut.dmem_rsp_ready = 1'b1;
        if (CERT) begin
            cancel_edge();
            busy_config();
            fallback_error();
            physical_map();
            layer_reset();
        end else no_cert();
        finished = 1;
    end
endmodule

module tb_h2t;
    bit clk;
    wire a, b;
    always #5 clk = ~clk;
    fixture with_cert(clk, a);
    fixture #(.CERT(0)) without_cert(clk, b);
    initial begin
        wait (a && b);
        $display("COMPLETE");
        $finish;
    end
    initial #1000000 $fatal(1, "timeout");
endmodule
