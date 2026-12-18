`timescale 1ns/1ps
module plic_formal(input logic clk, reset, fire, wr, input logic [21:0] off,
                   input logic [31:0] data, input logic [8:1] src);
    logic started = 0;
    wire rst = !started || reset;
    wire [31:0] rdata;
    wire meip;
    h2t_plic dut(.*);

    wire claim = fire && !wr && off == 22'h200004;
    wire complete = fire && wr && off == 22'h200004;
    wire [8:1] live = src & ~dut.claimed;
    wire [8:1] eligible;
    wire [23:0] priorities;
    for (genvar i=1; i<=8; i++) begin
        assign eligible[i] = live[i] && dut.en[i] && dut.prio[i] > dut.thr;
        assign priorities[3*(i-1)+:3] = dut.prio[i];
    end
    // P2 (§6.2): search descending IDs, replacing on equal priority.
    logic [31:0] winner;
    logic [2:0] maximum;
    always_comb begin
        winner = 0;
        maximum = 0;
        for (int i=8; i>=1; i--) begin
            if (eligible[i] && dut.prio[i] >= maximum) begin
                maximum = dut.prio[i];
                winner = i;
            end
        end
    end

    logic [31:0] expected_id;
    logic [8:1] old_claimed, clear_mask;
    logic [34:0] old_config;
    wire [34:0] config_bits = {priorities,dut.en,dut.thr};
    logic check_claim, check_read, expected_meip;
    always_ff @(posedge clk) begin
        started <= 1;
        // P1 (§6.2): live levels, even before any register access.
        assert (dut.pending == live);
        // P3 (§6.2): sample live eligibility on every edge, even without fire.
        expected_meip <= !rst && (|eligible);
        if (started) P3: assert (meip == expected_meip);

        check_claim <= !rst && claim;
        expected_id <= winner;
        old_claimed <= rst ? 0 : dut.claimed;
        for (int i=1; i<=8; i++)
            clear_mask[i] <= !rst && complete && data == i;
        check_read <= !rst && fire && !wr;
        old_config <= config_bits;
        if (started) begin
            // P2 (§6.2): registered response to the preceding claim.
            if (check_claim) P2: assert (rdata == expected_id);
            // P4 (§6.2): use the actual response. Zero selects no bit.
            // Full-width complete comparison above also rejects aliased IDs.
            for (int i=1; i<=8; i++)
                assert (dut.claimed[i] == ((old_claimed[i] && !clear_mask[i]) ||
                                           (check_claim && rdata == i)));
            // P5 (§6.3): all reads preserve config, only claim may change gateways.
            if (check_read) begin
                assert (config_bits == old_config);
                if (!check_claim) assert (dut.claimed == old_claimed);
            end
        end
    end
endmodule
