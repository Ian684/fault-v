`timescale 1ns/1ps
// G0/Alt-1 baseline: measure Fault-V 1.0 (unmodified RTL from final/design/rtl) DOT4 accelerator and DMA
// service intervals on the real SRAM-backed memory + arbiter. Prints machine-readable RESULT lines.
// Not a replacement for G2 counters; it establishes the A0/M0 feed baseline for H-A.
module tb_feed_baseline;
    import fault_v_stream_pkg::*;
    parameter int DELAY = 1;   // DMEM RESPONSE_DELAY (SoC default 1)
    logic clk = 0, rst = 1;
    always #5 clk = ~clk;
    // config ports (driven by TB tasks)
    logic acc_cv, acc_cw, dma_cv, dma_cw; logic [31:0] cfg_addr, cfg_wdata;
    logic acc_cr, acc_rv, acc_re, dma_cr, dma_rv, dma_re; logic [31:0] acc_rd, dma_rd;
    // masters
    logic [2:0] m_req_valid, m_req_write, m_req_ready, m_rsp_valid, m_rsp_err, m_rsp_ready;
    logic [2:0][31:0] m_req_addr, m_req_wdata, m_rsp_data;
    logic [2:0][3:0] m_req_wstrb;
    logic b_req_valid, b_req_write, b_req_ready, b_rsp_valid, b_rsp_err, b_rsp_ready, pending;
    logic [31:0] b_req_addr, b_req_wdata, b_rsp_data, pstat; logic [3:0] b_req_wstrb; logic [1:0] owner;
    logic boot_valid = 0, boot_ready; logic [31:0] boot_addr, boot_wdata;
    logic dma_busy, acc_busy; logic [31:0] dma_a, dma_b, dma_dst, dma_count, acc_a, acc_b, acc_dst, acc_count;
    assign m_req_valid[0] = 0; assign m_req_write[0] = 0; assign m_req_addr[0] = 0; assign m_req_wdata[0] = 0;
    assign m_req_wstrb[0] = 0; assign m_rsp_ready[0] = 1;
    fault_v_mem_arbiter u_arb(.clk, .rst, .m_req_valid, .m_req_write, .m_req_addr, .m_req_wdata, .m_req_wstrb,
        .m_req_ready, .m_rsp_valid, .m_rsp_err, .m_rsp_data, .m_rsp_ready, .req_valid(b_req_valid),
        .req_write(b_req_write), .req_addr(b_req_addr), .req_wdata(b_req_wdata), .req_wstrb(b_req_wstrb),
        .req_ready(b_req_ready), .rsp_valid(b_rsp_valid), .rsp_err(b_rsp_err), .rsp_data(b_rsp_data),
        .rsp_ready(b_rsp_ready), .pending, .owner);
    fault_v_dma u_dma(.clk, .rst, .cfg_req_valid(dma_cv), .cfg_req_write(dma_cw), .cfg_req_addr(cfg_addr),
        .cfg_req_wdata(cfg_wdata), .cfg_req_wstrb(4'hf), .cfg_req_ready(dma_cr), .cfg_rsp_valid(dma_rv),
        .cfg_rsp_err(dma_re), .cfg_rsp_data(dma_rd), .cfg_rsp_ready(1'b1),
        .mem_req_valid(m_req_valid[1]), .mem_req_write(m_req_write[1]), .mem_req_addr(m_req_addr[1]),
        .mem_req_wdata(m_req_wdata[1]), .mem_req_wstrb(m_req_wstrb[1]), .mem_req_ready(m_req_ready[1]),
        .mem_rsp_valid(m_rsp_valid[1]), .mem_rsp_err(m_rsp_err[1]), .mem_rsp_data(m_rsp_data[1]),
        .mem_rsp_ready(m_rsp_ready[1]), .acc_busy, .acc_a, .acc_b, .acc_dst, .acc_count,
        .busy(dma_busy), .src_a(dma_a), .src_b(dma_b), .dst(dma_dst), .count(dma_count));
    fault_v_accelerator u_acc(.clk, .rst, .cfg_req_valid(acc_cv), .cfg_req_write(acc_cw), .cfg_req_addr(cfg_addr),
        .cfg_req_wdata(cfg_wdata), .cfg_req_wstrb(4'hf), .cfg_req_ready(acc_cr), .cfg_rsp_valid(acc_rv),
        .cfg_rsp_err(acc_re), .cfg_rsp_data(acc_rd), .cfg_rsp_ready(1'b1),
        .mem_req_valid(m_req_valid[2]), .mem_req_write(m_req_write[2]), .mem_req_addr(m_req_addr[2]),
        .mem_req_wdata(m_req_wdata[2]), .mem_req_wstrb(m_req_wstrb[2]), .mem_req_ready(m_req_ready[2]),
        .mem_rsp_valid(m_rsp_valid[2]), .mem_rsp_err(m_rsp_err[2]), .mem_rsp_data(m_rsp_data[2]),
        .mem_rsp_ready(m_rsp_ready[2]), .dma_busy, .dma_a, .dma_dst, .dma_count,
        .busy(acc_busy), .src_a(acc_a), .src_b(acc_b), .dst(acc_dst), .count(acc_count));
    fault_v_memory #(.BASE_ADDR(32'h10000000), .WITH_STATUS(1), .RESPONSE_DELAY(DELAY)) u_dmem(
        .clk, .rst, .req_valid(b_req_valid), .req_ready(b_req_ready), .req_write(b_req_write), .req_addr(b_req_addr),
        .req_wdata(b_req_wdata), .req_wstrb(b_req_wstrb), .rsp_valid(b_rsp_valid), .rsp_ready(b_rsp_ready),
        .rsp_data(b_rsp_data), .rsp_err(b_rsp_err), .program_status(pstat), .boot_valid, .boot_addr,
        .boot_wdata, .boot_wstrb(4'hf), .boot_ready);

    localparam logic [31:0] A = 32'h10000000, B = 32'h10001000, D = 32'h10002000, C = 32'h10002800;
    localparam logic [31:0] ACC = 32'h20000400, DMA = 32'h20000300;
    logic [31:0] amem [0:1023], bmem [0:1023];
    integer errors = 0;
    // memory-bus activity counters over the measured interval
    longint unsigned busy_cycles, req_cycles;
    logic counting = 0;
    always @(posedge clk) if (counting) begin
        busy_cycles <= busy_cycles + 1;
        if (b_req_valid && b_req_ready) req_cycles <= req_cycles + 1;
    end

    int dbg = 0;
    always @(posedge clk) if (dbg && u_acc.state == u_acc.PUSH && u_acc.pipe_req_ready)
        $display("DBG push issued=%0d a=%h b=%h exp_a=%h exp_b=%h", u_acc.issued, u_acc.a_hold, u_acc.b_hold,
                 amem[u_acc.issued], bmem[u_acc.issued]);
    always @(posedge clk) if (dbg && b_req_valid && b_req_ready)
        $display("DBG memreq owner=%0d addr=%h write=%0d", u_arb.grant, b_req_addr, b_req_write);
    always @(posedge clk) if (dbg && b_rsp_valid && b_rsp_ready)
        $display("DBG memrsp data=%h", b_rsp_data);
    task automatic boot_write(input logic [31:0] addr, data);
        boot_addr = addr; boot_wdata = data; boot_valid = 1;
        do @(posedge clk); while (!boot_ready);
        #1 boot_valid = 0;
    endtask
    task automatic cfg_write(input bit is_acc, input logic [31:0] addr, data);
        cfg_addr = addr; cfg_wdata = data;
        if (is_acc) begin acc_cv = 1; acc_cw = 1; end else begin dma_cv = 1; dma_cw = 1; end
        do @(posedge clk); while (!(is_acc ? acc_cr : dma_cr));
        #1 acc_cv = 0; dma_cv = 0;
        @(posedge clk);
    endtask

    function automatic int dot4(input logic [31:0] a, b);
        int s;
        s = 0;
        for (int k = 0; k < 4; k++) s = s + $signed(a[k*8+:8]) * $signed(b[k*8+:8]);
        return s;
    endfunction

    task automatic run_acc(input int n);
        longint t0, t1; int expect_v = 0;
        for (int i = 0; i < n; i++) expect_v = expect_v + dot4(amem[i], bmem[i]);  // explicit form (xsim mis-handled +=)
        cfg_write(1, ACC + 8, A); cfg_write(1, ACC + 12, B); cfg_write(1, ACC + 16, D); cfg_write(1, ACC + 20, n);
        busy_cycles = 0; req_cycles = 0;
        cfg_addr = ACC; cfg_wdata = 1; acc_cv = 1; acc_cw = 1;
        do @(posedge clk); while (!acc_cr);
        #1 acc_cv = 0; t0 = $time / 10; counting = 1;
        do @(posedge clk); while (acc_busy);
        t1 = $time / 10; counting = 0;
        // result check: peek the SRAM model behind dst (word 0x800 -> bank 4, row 0)
        if ($signed(u_dmem.banks[4].u_sram.mem[0]) !== expect_v) begin
            errors++; $display("MISMATCH acc n=%0d got %0d exp %0d", n, $signed(u_dmem.banks[4].u_sram.mem[0]), expect_v);
        end
        $display("RESULT kind=acc delay=%0d n=%0d cycles=%0d cyc_per_group=%0.3f mac_per_cycle=%0.3f mem_req=%0d expected=%0d",
                 DELAY, n, t1 - t0, real'(t1 - t0) / n, 4.0 * n / real'(t1 - t0), req_cycles, expect_v);
    endtask

    task automatic run_dma(input int n);
        longint t0, t1;
        cfg_write(0, DMA + 8, A); cfg_write(0, DMA + 16, C); cfg_write(0, DMA + 20, n);
        busy_cycles = 0; req_cycles = 0;
        cfg_addr = DMA; cfg_wdata = 1; dma_cv = 1; dma_cw = 1;
        do @(posedge clk); while (!dma_cr);
        #1 dma_cv = 0; t0 = $time / 10; counting = 1;
        do @(posedge clk); while (dma_busy);
        t1 = $time / 10; counting = 0;
        $display("RESULT kind=dma delay=%0d n=%0d cycles=%0d cyc_per_word=%0.3f mem_req=%0d", DELAY, n, t1 - t0,
                 real'(t1 - t0) / n, req_cycles);
    endtask

    initial begin
        acc_cv = 0; acc_cw = 0; dma_cv = 0; dma_cw = 0; cfg_addr = 0; cfg_wdata = 0;
        repeat (4) @(posedge clk); rst = 0; repeat (2) @(posedge clk);
        for (int i = 0; i < 512; i++) begin
            amem[i] = $urandom; bmem[i] = $urandom;
            boot_write(A + 4 * i, amem[i]); boot_write(B + 4 * i, bmem[i]);
        end
        repeat (4) @(posedge clk);  // let the last boot write land in the SRAM model
        begin : preload_check
            int bad = 0;
            for (int i = 0; i < 512; i++) begin
                if (u_dmem.banks[0].u_sram.mem[i] !== amem[i]) begin bad++; $display("BAD A %0d %h %h", i, amem[i], u_dmem.banks[0].u_sram.mem[i]); end
                if (u_dmem.banks[2].u_sram.mem[i] !== bmem[i]) begin bad++; $display("BAD B %0d %h %h", i, bmem[i], u_dmem.banks[2].u_sram.mem[i]); end
            end
            $display("PRELOAD_CHECK bad=%0d a0=%h mem0=%h a1=%h mem1=%h", bad, amem[0], u_dmem.banks[0].u_sram.mem[0],
                     amem[1], u_dmem.banks[0].u_sram.mem[1]);
        end
        run_acc(1); run_acc(4); run_acc(16); run_acc(64); run_acc(256); run_acc(512);
        run_dma(1); run_dma(16); run_dma(256);
        $display("DONE errors=%0d %s", errors, errors == 0 ? "PASS" : "FAIL");
        $finish;
    end
endmodule
