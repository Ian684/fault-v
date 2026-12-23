// Test logic of H2L. One generator serves both uses:
//   mode 1  built-in self test: load the settings, pulse `start`, wait for `done`; `pass` compares the signature with the golden one.
//   mode 2  compressed scan patterns from a tester: the channel bits are mixed into the generator while the chains shift.
// Pins: 2 mode, start, ch_shift, ch_clear, CIN + COUT channels, busy, done, pass. mode 0 = normal operation and reset of this block.
// Settings (mode 1, not busy): {golden[63:0], patterns[23:0]} enter at ch_in[0] with ch_shift, lowest bit first. After `done`,
// ch_shift shows the signature at ch_out[0], lowest bit first.
module h2l_test #(parameter int LEN = 126, parameter logic [63:0] SEED = 64'h9e3779b97f4a7c15) (
    input  logic       clk,
    input  logic [1:0] mode,
    input  logic       start, ch_shift, ch_clear,
    input  logic [`H2L_CIN-1:0]  ch_in,
    output logic [`H2L_COUT-1:0] ch_out,
    output logic       busy, done, pass,
    output logic       test_mode, scan_enable,
    output logic [`H2L_CH-1:0] scan_in,
    input  logic [`H2L_CH-1:0] scan_out
);
    `include "h2l_cfg.svh"
    typedef enum logic [1:0] {IDLE, SHIFT, CAPTURE, DONE} state_t;
    state_t state;
    logic [63:0] gen, sig, golden;
    logic [23:0] patterns, count;
    logic [$clog2(LEN)-1:0] pos;

    function automatic logic [63:0] step(input logic [63:0] s);
        step = {s[62:0], 1'b0} ^ (s[63] ? POLY : 64'd0);
    endfunction

    assign test_mode = mode != 2'd0;
    assign scan_enable = mode == 2'd1 ? state == SHIFT : mode == 2'd2 && ch_shift;
    assign scan_in = spread(gen);
    assign busy = state == SHIFT || state == CAPTURE;
    assign done = state == DONE;
    assign pass = done && sig == golden;
    assign ch_out = mode == 2'd1 ? {{(COUT-1){1'b0}}, sig[0]} : fold(scan_out);

    always_ff @(posedge clk) begin
        if (mode == 2'd0) begin
            state <= IDLE; gen <= '0; sig <= '0; golden <= '0; patterns <= '0; count <= '0; pos <= '0;
        end else if (mode == 2'd2) begin
            if (ch_clear) gen <= '0;
            else if (ch_shift) gen <= step(gen) ^ inject(ch_in);
        end else case (state)
            IDLE: if (start) begin
                state <= SHIFT; gen <= SEED; sig <= '0; count <= '0; pos <= '0;
            end else if (ch_shift) {golden, patterns} <= {ch_in[0], golden, patterns[23:1]};
            SHIFT: begin
                gen <= step(gen);
                if (count != 0) sig <= step(sig) ^ scan_out;    // the first load pushes out unknown values
                pos <= pos + 1'b1;
                if (pos == LEN-1) begin pos <= '0; state <= count == patterns ? DONE : CAPTURE; end
            end
            CAPTURE: begin count <= count + 1'b1; state <= SHIFT; end
            DONE: if (ch_shift) sig <= {sig[0], sig[63:1]};
        endcase
    end
endmodule
