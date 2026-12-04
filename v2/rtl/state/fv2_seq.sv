`timescale 1ns/1ps
// Fault-V 2.0 G5 hardware streaming-state sequencer (ADR-0020): ring table + layer table + fv2_dot_engine2.
//
// Rings. Ring r occupies C frames of fb bytes from word `base` (C*fb a multiple of 4). Frames are written strictly
// in index order, so the ring holds exactly the frames [hi - C + 1, hi] (Invariant I). EPOCH zero-fills every ring
// and sets hi = -1: the slots then hold frames -C..-1, which are 0 by the numeric contract (per-layer zero padding),
// so I holds from the first cycle of an epoch. Indices are W-bit modular; all comparisons use W-bit differences,
// which equal the true differences while every live distance is below 2^(W-1) (Lemma W, spec/theorem_R.md).
//
// Commands (cmd_valid/cmd_ready; one at a time; any error is sticky until the next EPOCH):
//   EPOCH            zero-fill all configured rings, hi = -1, rd_lo = 0, epoch_id++, clear error.
//   INPUT r,count    the CPU has written `count` new frames after hi in ring r: hi += count. OVERWRITE if the new
//                    frames would overwrite a frame the consumer has not released (new hi >= rd_lo + C).
//   RUN e,n_end      layer entry e:
//     CONV        for n = hi_out+1 .. n_end-1: window [a, a+k-1], a = n*s+s-k, of the input ring must lie in
//                 [hi_in-C_in+1, hi_in] (else STALE: not produced yet / already overwritten); frame n must not
//                 overwrite an unreleased output frame (else OVERWRITE); then one engine descriptor (M = Cout,
//                 bias table, RQNT8 + ReLU, packed int8) reads the window through the engine's B ring port and
//                 writes frame n; commit hi_out = n and release input frames < a + s.
//     DENSE_RING  window = last k frames [hi_in-k+1, hi_in] (flat head), result to out_buf; release < a + s.
//     DENSE_BUF   in_buf -> out_buf (raw int32 if rq = 0).
//   RELEASE r,idx    a consumer outside the engine (CPU, e.g. GAP head) releases frames < idx of ring r.
// Error causes: 1 STALE, 2 OVERWRITE, 3 ALIGN, 4 ENGINE (engine cause in status), 5 BADCMD (no EPOCH since reset,
//   bad entry/ring, negative position count).
module fv2_seq #(
    parameter int AW = 14,
    parameter int P = 1,
    parameter int W = 16,          // index width (modular)
    parameter int NR = 4,          // rings
    parameter int NL = 6           // layer entries
) (
    input  logic            clk, rst,
    // configuration (CPU MMIO)
    input  logic            cfg_we,
    input  logic [7:0]      cfg_addr,
    input  logic [31:0]     cfg_wdata,
    // commands
    input  logic            cmd_valid,
    output logic            cmd_ready,
    input  logic [1:0]      cmd_op,            // 0 EPOCH, 1 INPUT, 2 RUN, 3 RELEASE
    input  logic [3:0]      cmd_id,            // ring (INPUT) or layer entry (RUN)
    input  logic [W-1:0]    cmd_arg,           // count (INPUT) or n_end (RUN CONV)
    // status
    input  logic [7:0]      stat_addr,
    output logic [31:0]     stat_rdata,
    output logic            busy, err,
    // memory (same contract as fv2_dot_engine2)
    output logic [P-1:0]    ra_en,
    output logic [P*AW-1:0] ra_addr,
    input  logic [P*32-1:0] ra_data,
    output logic            rb_en,
    output logic [AW-1:0]   rb_addr,
    input  logic [31:0]     rb_data,
    output logic            w_valid,
    input  logic            w_ready,
    output logic [AW-1:0]   w_addr,
    output logic [31:0]     w_data
);
    typedef enum logic [3:0] {S_IDLE, S_FILL, S_POS1, S_POS2, S_START, S_WAIT, S_DENSE, S_ERR} st_t;
    localparam logic [1:0] K_CONV = 0, K_DRING = 1, K_DBUF = 2;
    st_t st;
    // ---------------- configuration ----------------
    logic [AW-1:0] r_base [NR];
    logic [W-2:0]  r_cap  [NR];
    logic [7:0]    r_fb   [NR];
    logic [1:0]    l_kind [NL];
    logic [2:0]    l_in [NL], l_out [NL];
    logic          l_rq [NL], l_relu [NL];
    logic [15:0]   l_k [NL];
    logic [7:0]    l_s [NL];
    logic [10:0]   l_cout [NL], l_g [NL];
    logic [AW-1:0] l_w [NL], l_as [NL], l_bias [NL], l_inbuf [NL], l_outbuf [NL];
    logic [15:0]   l_m [NL];
    logic [4:0]    l_sh [NL];
    always_ff @(posedge clk) begin
        if (rst) begin
            for (int r = 0; r < NR; r++) begin r_base[r] <= 0; r_cap[r] <= 0; r_fb[r] <= 0; end
            for (int e = 0; e < NL; e++) begin l_kind[e] <= 3; l_cout[e] <= 0; end
        end else if (cfg_we && (st == S_IDLE || st == S_ERR)) begin
            if (cfg_addr < 8'h40) begin
                if (cfg_addr[5:2] < NR) case (cfg_addr[1:0])
                    0: r_base[cfg_addr[5:2]] <= cfg_wdata[AW-1:0];
                    1: r_cap[cfg_addr[5:2]]  <= cfg_wdata[W-2:0];
                    2: r_fb[cfg_addr[5:2]]   <= cfg_wdata[7:0];
                    default: ;
                endcase
            end else if (cfg_addr[6:3] < NL) begin
                automatic int e = cfg_addr[6:3];
                case (cfg_addr[2:0])
                    0: begin l_kind[e] <= cfg_wdata[1:0]; l_in[e] <= cfg_wdata[4:2]; l_out[e] <= cfg_wdata[7:5];
                             l_relu[e] <= cfg_wdata[8]; l_rq[e] <= cfg_wdata[9]; end
                    1: begin l_k[e] <= cfg_wdata[15:0]; l_s[e] <= cfg_wdata[23:16]; end
                    2: begin l_cout[e] <= cfg_wdata[10:0]; l_g[e] <= cfg_wdata[26:16]; end
                    3: l_w[e] <= cfg_wdata[AW-1:0];
                    4: l_as[e] <= cfg_wdata[AW-1:0];
                    5: l_bias[e] <= cfg_wdata[AW-1:0];
                    6: begin l_m[e] <= cfg_wdata[15:0]; l_sh[e] <= cfg_wdata[20:16]; end
                    7: begin l_outbuf[e] <= cfg_wdata[AW-1:0]; l_inbuf[e] <= cfg_wdata[16 +: AW]; end
                endcase
            end
        end
    end

    // ---------------- ring state ----------------
    logic [W-1:0]  hi [NR], rd_lo [NR];
    logic [W-2:0]  slot_hi [NR];
    logic inited, err_r;
    logic [2:0] cause;
    logic [2:0] eng_cause_r;
    logic [15:0] epoch_id;
    logic [31:0] cnt_jobs, cnt_busy;
    // ring geometry helpers
    function automatic logic [AW:0] rwords(input int r);
        return (AW+1)'((32'(r_cap[r]) * 32'(r_fb[r])) >> 2);
    endfunction

    // ---------------- current command ----------------
    logic [3:0] e_cur;
    logic [2:0] ri, ro;                  // input / output ring of the current entry
    logic [W-1:0] n, n_end;
    logic [W-1:0] a_r;                   // window start (index)
    logic [W-2:0] slot_a, slot_n;
    logic [AW-1:0] b_base_r, dst_r;
    logic [AW:0] b_lim_r, b_wrap_r;
    logic linear_b;
    // POS1 arithmetic (registered into POS2)
    wire [W-1:0] a_c    = W'(n * W'(l_s[e_cur])) + W'(l_s[e_cur]) - W'(l_k[e_cur]);
    wire [W-1:0] last_c = a_c + W'(l_k[e_cur]) - 1;
    logic [W-1:0] last_r, dlo_r, dhi_r, dov_r;
    // ---------------- engine ----------------
    logic e_start; wire e_busy, e_done, e_accept, e_error, e_aborted; wire [2:0] e_cause;
    logic [10:0] e_g, e_m; logic [AW-1:0] e_a, e_as, e_b, e_dst, e_bias; logic [AW:0] e_blim, e_bwrap;
    logic e_rq, e_relu; logic [15:0] e_rqm; logic [4:0] e_rqsh;
    wire ew_valid; wire [AW-1:0] ew_addr; wire [31:0] ew_data; wire [31:0] c0, c1, c2, c3; wire [3:0] d0, d1;
    fv2_dot_engine2 #(.AW(AW), .P(P)) u_eng(
        .clk, .rst, .start(e_start), .abort(1'b0), .a_base(e_a), .b_base(e_b), .dst_base(e_dst), .a_stride(e_as),
        .b_stride('0), .bias_base(e_bias), .b_lim(e_blim), .b_wrap(e_bwrap), .groups(e_g), .outputs(e_m), .bias(32'd0),
        .bias_tbl(1'b1), .rq(e_rq), .relu(e_relu), .rq_m(e_rqm), .rq_sh(e_rqsh), .busy(e_busy), .done(e_done),
        .accept(e_accept), .error(e_error), .aborted(e_aborted), .cause(e_cause), .ra_en, .ra_addr, .ra_data, .rb_en,
        .rb_addr, .rb_data, .w_valid(ew_valid), .w_ready(w_ready && st != S_FILL), .w_addr(ew_addr), .w_data(ew_data),
        .cnt_busy(c0), .cnt_issue(c1), .cnt_bias(c2), .cnt_stall_wq(c3), .dbg_q_count(d0), .dbg_inflight(d1));
    // zero fill
    logic [2:0] fr; logic [AW:0] fw;
    assign w_valid = (st == S_FILL) ? (fw < rwords(fr)) : ew_valid;
    assign w_addr  = (st == S_FILL) ? AW'(r_base[fr] + AW'(fw)) : ew_addr;
    assign w_data  = (st == S_FILL) ? 32'd0 : ew_data;

    assign cmd_ready = st == S_IDLE;
    assign busy = st != S_IDLE && st != S_ERR;
    assign err = err_r;
    always_comb begin
        stat_rdata = 0;
        case (stat_addr) inside
            8'h00: stat_rdata = {16'(epoch_id), 8'(eng_cause_r), 1'b0, cause, err_r, busy, inited};
            8'h01: stat_rdata = cnt_jobs;
            8'h02: stat_rdata = cnt_busy;
            [8'h10:8'h17]: if (stat_addr[2:0] < NR) stat_rdata = 32'(hi[stat_addr[2:0]]);
            [8'h18:8'h1f]: if (stat_addr[2:0] < NR) stat_rdata = 32'(slot_hi[stat_addr[2:0]]);
            [8'h20:8'h27]: if (stat_addr[2:0] < NR) stat_rdata = 32'(rd_lo[stat_addr[2:0]]);
            default: ;
        endcase
    end
    // slot arithmetic: slot of index hi - d (0 <= d < C) given slot_hi; slot after slot_hi
    function automatic logic [W-2:0] slot_back(input logic [W-2:0] sh, input logic [W-1:0] d, input logic [W-2:0] c);
        return (W'(sh) >= d) ? (W-1)'(W'(sh) - d) : (W-1)'(W'(sh) + W'(c) - d);
    endfunction
    function automatic logic [W-2:0] slot_next(input logic [W-2:0] sh, input logic [W-2:0] c);
        return (sh + 1 == c) ? '0 : sh + 1;
    endfunction
    function automatic logic signed [W-1:0] sd(input logic [W-1:0] x);   // signed view of a W-bit difference
        return $signed(x);
    endfunction

    task automatic fail(input logic [2:0] c);
        err_r <= 1; cause <= c; st <= S_ERR;
    endtask

    always_ff @(posedge clk) begin
        if (rst) begin
            st <= S_IDLE; inited <= 0; err_r <= 0; cause <= 0; eng_cause_r <= 0; epoch_id <= 0; e_start <= 0;
            cnt_jobs <= 0; cnt_busy <= 0; fr <= 0; fw <= 0;
            for (int r = 0; r < NR; r++) begin hi[r] <= '1; rd_lo[r] <= 0; slot_hi[r] <= 0; end
        end else begin
            if (busy) cnt_busy <= cnt_busy + 1;
            case (st)
                S_IDLE, S_ERR: if (cmd_valid) begin
                    if (cmd_op == 0) begin                      // EPOCH
                        st <= S_FILL; fr <= 0; fw <= 0; err_r <= 0; cause <= 0; eng_cause_r <= 0;
                    end else if (st == S_ERR) ;                 // sticky error: only EPOCH is accepted
                    else if (!inited) fail(5);
                    else if (cmd_op == 1) begin                 // INPUT
                        automatic logic [2:0] r = cmd_id[2:0];
                        automatic logic [W-1:0] nh = hi[r] + cmd_arg;
                        if (cmd_id >= NR || r_cap[r] == 0) fail(5);
                        else if (cmd_arg > W'(r_cap[r]) || !(sd(nh - rd_lo[r]) < $signed(W'(r_cap[r])))) fail(2);
                        else begin
                            hi[r] <= nh;
                            // count <= C, so one conditional subtract replaces the modulo
                            slot_hi[r] <= (W'(slot_hi[r]) + cmd_arg >= W'(r_cap[r])) ? (W-1)'(W'(slot_hi[r]) + cmd_arg - W'(r_cap[r]))
                                                                                 : (W-1)'(W'(slot_hi[r]) + cmd_arg);
                        end
                    end else if (cmd_op == 2) begin             // RUN
                        e_cur <= cmd_id; ri <= l_in[cmd_id]; ro <= l_out[cmd_id]; n_end <= cmd_arg;
                        if (cmd_id >= NL || l_kind[cmd_id] == 3) fail(5);
                        else if (l_kind[cmd_id] == K_CONV) begin
                            n <= hi[l_out[cmd_id]] + 1;
                            if (sd(cmd_arg - (hi[l_out[cmd_id]] + 1)) < 0) fail(5);
                            else if (cmd_arg != hi[l_out[cmd_id]] + 1) st <= S_POS1;   // else: nothing to do
                        end else st <= S_DENSE;
                    end else begin                              // RELEASE r, idx (consumer outside the engine)
                        if (cmd_id >= NR) fail(5); else rd_lo[cmd_id[2:0]] <= cmd_arg;
                    end
                end
                S_FILL: begin                                   // zero-fill ring fr, word fw
                    if (fw < rwords(fr)) begin if (w_ready) fw <= fw + 1; end
                    else if (fr == NR - 1) begin
                        for (int r = 0; r < NR; r++) begin
                            hi[r] <= '1; rd_lo[r] <= 0; slot_hi[r] <= (r_cap[r] == 0) ? '0 : r_cap[r] - 1;
                        end
                        inited <= 1; epoch_id <= epoch_id + 1; st <= S_IDLE;
                    end else begin fr <= fr + 1; fw <= 0; end
                end
                S_POS1: begin                                   // window of position n
                    a_r <= a_c; last_r <= last_c;
                    dhi_r <= hi[ri] - last_c;                   // >= 0: last frame already produced
                    dlo_r <= hi[ri] - a_c;                      // < C_in: first frame not yet overwritten
                    dov_r <= n - rd_lo[ro];                     // < C_out: frame n overwrites only released frames
                    slot_n <= (r_cap[ro] == 0) ? '0 : slot_next(slot_hi[ro], r_cap[ro]);
                    st <= S_POS2;
                end
                S_POS2: begin
                    automatic logic [W-2:0] sa = slot_back(slot_hi[ri], dlo_r, r_cap[ri]);
                    automatic logic [31:0] boff = 32'(sa) * 32'(r_fb[ri]);
                    automatic logic [31:0] doff = 32'(slot_n) * 32'(r_fb[ro]);
                    if (sd(dhi_r) < 0 || !(dlo_r < W'(r_cap[ri]))) fail(1);
                    else if (!(sd(dov_r) < $signed(W'(r_cap[ro])))) fail(2);
                    else if (boff[1:0] != 0 || doff[1:0] != 0) fail(3);
                    else begin
                        e_a <= l_w[e_cur]; e_as <= l_as[e_cur]; e_bias <= l_bias[e_cur]; e_g <= l_g[e_cur];
                        e_m <= l_cout[e_cur]; e_rq <= 1; e_relu <= l_relu[e_cur]; e_rqm <= l_m[e_cur]; e_rqsh <= l_sh[e_cur];
                        e_b <= r_base[ri] + AW'(boff >> 2); e_blim <= (AW+1)'(r_base[ri]) + rwords(ri); e_bwrap <= rwords(ri);
                        e_dst <= r_base[ro] + AW'(doff >> 2);
                        e_start <= 1; st <= S_START;
                    end
                end
                S_DENSE: begin
                    automatic logic [W-1:0] dl = W'(l_k[e_cur]) - 1;
                    automatic logic [W-2:0] sa = slot_back(slot_hi[ri], dl, r_cap[ri]);
                    automatic logic [31:0] boff = 32'(sa) * 32'(r_fb[ri]);
                    e_a <= l_w[e_cur]; e_as <= l_as[e_cur]; e_bias <= l_bias[e_cur]; e_g <= l_g[e_cur];
                    e_m <= l_cout[e_cur]; e_rq <= l_rq[e_cur]; e_relu <= l_relu[e_cur]; e_rqm <= l_m[e_cur];
                    e_rqsh <= l_sh[e_cur]; e_dst <= l_outbuf[e_cur];
                    a_r <= hi[ri] - dl;
                    if (l_kind[e_cur] == K_DRING) begin
                        if (!(dl < W'(r_cap[ri]))) fail(1);
                        else if (boff[1:0] != 0) fail(3);
                        else begin
                            e_b <= r_base[ri] + AW'(boff >> 2); e_blim <= (AW+1)'(r_base[ri]) + rwords(ri);
                            e_bwrap <= rwords(ri); e_start <= 1; st <= S_START;
                        end
                    end else begin
                        e_b <= l_inbuf[e_cur]; e_blim <= 0; e_bwrap <= 0; e_start <= 1; st <= S_START;
                    end
                end
                S_START: if (e_accept) begin e_start <= 0; st <= S_WAIT; end
                S_WAIT: if (e_done) begin
                    cnt_jobs <= cnt_jobs + 1;
                    if (e_error) begin eng_cause_r <= e_cause; fail(4); end
                    else if (l_kind[e_cur] == K_CONV) begin
                        hi[ro] <= n; slot_hi[ro] <= slot_n; rd_lo[ri] <= a_r + W'(l_s[e_cur]);
                        n <= n + 1;
                        st <= (n + 1 == n_end) ? S_IDLE : S_POS1;
                    end else begin
                        if (l_kind[e_cur] == K_DRING) rd_lo[ri] <= a_r + W'(l_s[e_cur]);
                        st <= S_IDLE;
                    end
                end
                default: st <= S_IDLE;
            endcase
        end
    end
endmodule
