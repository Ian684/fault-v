`timescale 1ns/1ps
// JTAG transport (debug specification 0.13.2, chapter 6): 5-bit instruction register, IDCODE 1, dtmcs 0x10, dmi 0x11. TCK is
// independent of clk: one request and one answer cross with a toggle each, the data stands still while its toggle crosses.
module debug_dtm #(parameter logic [31:0] IDCODE = 32'h1fa57001) (
    input  logic        tck, tms, tdi, trst_n,
    output logic        tdo,
    input  logic        clk, rst,
    output logic        dmi_valid, dmi_write,
    output logic [6:0]  dmi_addr,
    output logic [31:0] dmi_wdata,
    input  logic [31:0] dmi_rdata
);
    typedef enum logic [3:0] {TLR, IDLE, SELDR, CAPDR, SHDR, EX1DR, PAUDR, EX2DR, UPDR, SELIR, CAPIR, SHIR, EX1IR, PAUIR, EX2IR, UPIR} tap_t;
    tap_t tap;
    logic [4:0] ir, ir_shift;
    logic [40:0] dr;
    logic [31:0] rdata_clk;
    logic req_t, ack_t, failed;                   // failed: an access while the last one was under way (dmistat 3, sticky)
    logic [1:0] ack_s;
    logic [2:0] req_s;
    logic [6:0] addr;
    logic [31:0] data;
    logic is_write;
    wire under_way = req_t != ack_s[1];
    always_ff @(posedge tck or negedge trst_n) begin
        if (!trst_n) tap <= TLR;
        else case (tap)
            TLR: tap <= tms ? TLR : IDLE;
            IDLE, UPDR, UPIR: tap <= tms ? SELDR : IDLE;
            SELDR: tap <= tms ? SELIR : CAPDR;
            CAPDR, SHDR: tap <= tms ? EX1DR : SHDR;
            EX1DR: tap <= tms ? UPDR : PAUDR;
            PAUDR: tap <= tms ? EX2DR : PAUDR;
            EX2DR: tap <= tms ? UPDR : SHDR;
            SELIR: tap <= tms ? TLR : CAPIR;
            CAPIR, SHIR: tap <= tms ? EX1IR : SHIR;
            EX1IR: tap <= tms ? UPIR : PAUIR;
            PAUIR: tap <= tms ? EX2IR : PAUIR;
            default: tap <= tms ? UPIR : SHIR;    // EX2IR
        endcase
    end
    always_ff @(posedge tck or negedge trst_n) begin
        if (!trst_n) begin
            ir <= 5'h01; ir_shift <= 0; dr <= 0; req_t <= 0; ack_s <= 0; failed <= 0; addr <= 0; data <= 0; is_write <= 0;
        end else begin
            ack_s <= {ack_s[0], ack_t};
            case (tap)
                TLR: ir <= 5'h01;
                CAPIR: ir_shift <= 5'h01;
                SHIR: ir_shift <= {tdi, ir_shift[4:1]};
                UPIR: ir <= ir_shift;
                CAPDR: case (ir)
                    5'h01: dr <= {9'b0, IDCODE};
                    5'h10: dr <= {9'b0, 17'b0, 3'd1, {2{failed}}, 6'd7, 4'd1};
                    5'h11: begin
                        dr <= {addr, rdata_clk, {2{failed || under_way}}};
                        if (under_way) failed <= 1;
                    end
                    default: dr <= 0;
                endcase
                SHDR: case (ir)
                    5'h11: dr <= {tdi, dr[40:1]};
                    5'h01, 5'h10: dr <= {9'b0, tdi, dr[31:1]};
                    default: dr <= {40'b0, tdi};
                endcase
                UPDR: begin
                    if (ir == 5'h10 && (dr[16] || dr[17])) failed <= 0;
                    if (ir == 5'h11 && !failed && (dr[1:0] == 1 || dr[1:0] == 2)) begin
                        if (under_way) failed <= 1;
                        else begin {addr, data} <= dr[40:2]; is_write <= dr[1]; req_t <= !req_t; end
                    end
                end
                default: ;
            endcase
        end
    end
    always_ff @(negedge tck or negedge trst_n) if (!trst_n) tdo <= 0; else tdo <= tap == SHIR ? ir_shift[0] : dr[0];
    // clk side
    assign dmi_valid = req_s[2] != req_s[1], dmi_write = is_write, dmi_addr = addr, dmi_wdata = data;
    always_ff @(posedge clk) begin
        if (rst) begin req_s <= 0; ack_t <= 0; rdata_clk <= 0; end
        else begin
            req_s <= {req_s[1:0], req_t};
            if (dmi_valid) begin ack_t <= req_s[1]; if (!is_write) rdata_clk <= dmi_rdata; end
        end
    end
endmodule
