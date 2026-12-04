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
    typedef enum logic [3:0] {S_IDLE, S_FILL, S_POS1, S_POS2, S_START, S_WAIT, S_DENSE, S_ERR, S_CHK} st_t;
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
            end else if (cfg_addr[7:6] == 2'b01 && cfg_addr[5:3] < NL) begin   // 0x40 + e*8 + f (NL <= 8)
                automatic int e = cfg_addr[5:3];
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
    // ring size in words, registered (updated every cycle from the config; commands come later)
    logic [AW:0] r_words [NR];
    always_ff @(posedge clk) for (int r = 0; r < NR; r++) r_words[r] <= (AW+1)'((32'(r_cap[r]) * 32'(r_fb[r])) >> 2);
    function automatic logic [AW:0] rwords(input int r);
        return r_words[r];
    endfunction

    // ---------------- current command ----------------
    logic [3:0] e_cur;
    logic [2:0] ri, ro;                  // input / output ring of the current entry
    logic [W-1:0] n, n_end;
    logic [W-1:0] a_r;                   // window start (index)
    logic [W-2:0] slot_n;
    // POS1: window start of position n (registered into POS2)
    wire [W-1:0] a_c = W'(n * W'(l_s[e_cur])) + W'(l_s[e_cur]) - W'(l_k[e_cur]);
    // all ring index checks go through fv2_ring_chk (proven, verify/formal/ring_chk)
    // timing (G5): the checks see only registered inputs (a_r, n, ring state); their outputs are registered in S_CHK
    wire [W-1:0] a_sel = a_r;
    logic dense_r;
    // ring-table operands of the current entry, registered in POS1 / DENSE (the ring check then sees only flops)
    logic [W-1:0] hi_ir, rd_or; logic [W-2:0] cap_ir, slh_ir, cap_or, slh_or; logic [7:0] fb_ir, fb_or; logic [15:0] k_r;
    logic ckr_stale, ckr_over; logic [W-2:0] ckr_sa, ckr_sn;
    // POS2: byte offsets and the ALIGN test from the registered slots (same expressions as fv2_ring_chk.boff/doff/misalign)
    wire [31:0] p2_boff = 32'(ckr_sa) * 32'(fb_ir);
    wire [31:0] p2_doff = 32'(ckr_sn) * 32'(fb_or);
    wire p2_mis = p2_boff[1:0] != 2'd0 || p2_doff[1:0] != 2'd0;
    wire ck_stale, ck_over, ck_mis; wire [W-2:0] ck_sa, ck_sn; wire [31:0] ck_boff, ck_doff;
    fv2_ring_chk #(.W(W)) u_chk(.hi_i(hi_ir), .a(a_sel), .n(n), .rd_o(rd_or), .cap_i(cap_ir),
        .slot_hi_i(slh_ir), .cap_o(cap_or), .slot_hi_o(slh_or), .k(k_r), .fb_i(fb_ir),
        .fb_o(fb_or), .stale(ck_stale), .over(ck_over), .misalign(ck_mis),
        .slot_a(ck_sa), .slot_n(ck_sn), .boff(ck_boff), .doff(ck_doff));
    // INPUT: frames hi+1 .. hi+count are written; the last one must not overwrite an unreleased frame
    wire [2:0] ri_in = cmd_id[2:0];
    wire ckin_over; wire ckin_u0, ckin_u1; wire [W-2:0] ckin_u2, ckin_u3; wire [31:0] ckin_u4, ckin_u5;
    fv2_ring_chk #(.W(W)) u_chk_in(.hi_i('0), .a('0), .n(hi[ri_in] + cmd_arg), .rd_o(rd_lo[ri_in]), .cap_i('1),
        .slot_hi_i('0), .cap_o(r_cap[ri_in]), .slot_hi_o('0), .k(16'd1), .fb_i(8'd4), .fb_o(8'd4), .stale(ckin_u0),
        .over(ckin_over), .misalign(ckin_u1), .slot_a(ckin_u2), .slot_n(ckin_u3), .boff(ckin_u4), .doff(ckin_u5));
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
            8'h00: stat_rdata = {epoch_id, 5'd0, eng_cause_r, 1'b0, cause, 1'b0, err_r, busy, inited};  // [0] inited [1] busy [2] err [6:4] cause [10:8] engine cause [31:16] epoch
            8'h01: stat_rdata = cnt_jobs;
            8'h02: stat_rdata = cnt_busy;
            [8'h10:8'h17]: if (stat_addr[2:0] < NR) stat_rdata = 32'(hi[stat_addr[2:0]]);
            [8'h18:8'h1f]: if (stat_addr[2:0] < NR) stat_rdata = 32'(slot_hi[stat_addr[2:0]]);
            [8'h20:8'h27]: if (stat_addr[2:0] < NR) stat_rdata = 32'(rd_lo[stat_addr[2:0]]);
            default: ;
        endcase
    end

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
                        else if ({1'b0, cmd_arg} > {2'b00, r_cap[r]} || ckin_over) fail(2);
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
                            automatic logic [W-1:0] dd = cmd_arg - (hi[l_out[cmd_id]] + 1'b1);
                            n <= hi[l_out[cmd_id]] + 1;
                            if (dd[W-1]) fail(5);
                            else if (cmd_arg != W'(hi[l_out[cmd_id]] + 1)) st <= S_POS1;   // else: nothing to do (W-bit compare)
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
                    a_r <= a_c; dense_r <= 0;
                    hi_ir <= hi[ri]; cap_ir <= r_cap[ri]; slh_ir <= slot_hi[ri]; fb_ir <= r_fb[ri]; k_r <= l_k[e_cur];
                    rd_or <= rd_lo[ro]; cap_or <= r_cap[ro]; slh_or <= slot_hi[ro]; fb_or <= r_fb[ro];
                    st <= S_CHK;
                end
                S_CHK: begin                                    // register the ring checks (u_chk on a_r)
                    ckr_stale <= ck_stale; ckr_over <= ck_over && !dense_r; ckr_sa <= ck_sa; ckr_sn <= ck_sn;
                    st <= S_POS2;
                end
                S_POS2: begin                                   // decide on the registered checks
                    if (ckr_stale) fail(1);
                    else if (ckr_over) fail(2);
                    else if (p2_mis) fail(3);
                    else begin
                        e_a <= l_w[e_cur]; e_as <= l_as[e_cur]; e_bias <= l_bias[e_cur]; e_g <= l_g[e_cur];
                        e_m <= l_cout[e_cur]; e_relu <= l_relu[e_cur]; e_rqm <= l_m[e_cur]; e_rqsh <= l_sh[e_cur];
                        e_b <= r_base[ri] + AW'(p2_boff >> 2); e_blim <= (AW+1)'(r_base[ri]) + rwords(ri); e_bwrap <= rwords(ri);
                        if (dense_r) begin e_rq <= l_rq[e_cur]; e_dst <= l_outbuf[e_cur]; end
                        else begin e_rq <= 1; e_dst <= r_base[ro] + AW'(p2_doff >> 2); slot_n <= ckr_sn; end
                        e_start <= 1; st <= S_START;
                    end
                end
                S_DENSE: begin                                  // DENSE_RING: window = last k frames; DENSE_BUF: buffers
                    if (l_kind[e_cur] == K_DRING) begin
                        a_r <= hi[ri] - (W'(l_k[e_cur]) - W'(1)); dense_r <= 1; st <= S_CHK;
                        hi_ir <= hi[ri]; cap_ir <= r_cap[ri]; slh_ir <= slot_hi[ri]; fb_ir <= r_fb[ri]; k_r <= l_k[e_cur];
                        rd_or <= rd_lo[ro]; cap_or <= r_cap[ro]; slh_or <= slot_hi[ro]; fb_or <= 8'd4;
                    end else begin
                        e_a <= l_w[e_cur]; e_as <= l_as[e_cur]; e_bias <= l_bias[e_cur]; e_g <= l_g[e_cur];
                        e_m <= l_cout[e_cur]; e_rq <= l_rq[e_cur]; e_relu <= l_relu[e_cur]; e_rqm <= l_m[e_cur];
                        e_rqsh <= l_sh[e_cur]; e_dst <= l_outbuf[e_cur];
                        e_b <= l_inbuf[e_cur]; e_blim <= 0; e_bwrap <= 0; e_start <= 1; st <= S_START;
                    end
                end
                S_START: if (e_accept) begin e_start <= 0; st <= S_WAIT; end
                S_WAIT: if (e_done) begin
                    cnt_jobs <= cnt_jobs + 1;
                    if (e_error) begin eng_cause_r <= e_cause; fail(4); end
                    else if (l_kind[e_cur] == K_CONV) begin
                        hi[ro] <= n; slot_hi[ro] <= slot_hi[ro];  /* MUTANT */ rd_lo[ri] <= a_r + W'(l_s[e_cur]);
                        n <= n + 1;
                        st <= (W'(n + 1) == n_end) ? S_IDLE : S_POS1;   // W-bit compare (wraps; G5 bug found at W=9)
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
