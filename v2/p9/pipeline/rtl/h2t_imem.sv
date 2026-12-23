`timescale 1ns/1ps
// Instruction memory of the pipelined variant: the banks, names and boot port of fault_v_memory, but one request per cycle is accepted.
// A response follows RESPONSE_DELAY + 1 cycles after its request, as before. The core always takes it, so there is no rsp_ready.
module h2t_imem #(parameter integer WORDS = 4096, parameter string INIT_FILE = "", parameter integer RESPONSE_DELAY = 1) (
    input  logic        clk, rst, req_valid,
    output logic        req_ready,
    input  logic [31:0] req_addr,
    output logic        rsp_valid, rsp_err,
    output logic [31:0] rsp_data,
    input  logic        boot_valid,
    input  logic [31:0] boot_addr, boot_wdata,
    input  logic [3:0]  boot_wstrb,
    output logic        boot_ready
);
    localparam integer BANKS = WORDS / 512, BANK_BITS = $clog2(BANKS), DELAY = RESPONSE_DELAY < 1 ? 1 : RESPONSE_DELAY;
    wire hit = req_addr[31:2] < 30'(WORDS) && req_addr[1:0] == 0, boot_hit = boot_addr[31:2] < 30'(WORDS) && boot_addr[1:0] == 0;
    wire fire = req_valid && req_ready, boot_fire = boot_valid && boot_ready;
    wire [BANKS-1:0][31:0] bank_data;
    logic pending, miss;
    logic [BANK_BITS-1:0] bank;
    logic [33:0] line [DELAY];                    // {valid, error, data}
    logic idle;
    assign req_ready = !rst && !boot_valid;
    assign boot_ready = idle && boot_hit;
    for (genvar k = 0; k < BANKS; k++) begin : banks
        wire selected = boot_fire ? (boot_addr[31:11]) == k : fire && hit && (req_addr[31:11]) == k;
        sky130_sram_2kbyte_1rw1r_32x512_8 u_sram(
            .clk0(clk), .csb0(!selected), .web0(!boot_fire), .wmask0(boot_wstrb), .addr0(boot_fire ? boot_addr[10:2] : req_addr[10:2]),
            .din0(boot_wdata), .dout0(bank_data[k]), .clk1(clk), .csb1(1'b1), .addr1(9'b0), .dout1());
    end
    assign {rsp_valid, rsp_err, rsp_data} = line[DELAY-1];
    always_comb begin
        idle = !pending;
        for (int i = 0; i < DELAY; i++) if (line[i][33]) idle = 0;
    end
    always_ff @(posedge clk) begin
        if (rst) begin pending <= 0; miss <= 0; bank <= 0; for (int i = 0; i < DELAY; i++) line[i] <= 0; end
        else begin
            pending <= fire; miss <= !hit; bank <= req_addr[11 +: BANK_BITS];
            line[0] <= {pending, pending && miss, pending && !miss ? bank_data[bank] : 32'b0};
            for (int i = 1; i < DELAY; i++) line[i] <= line[i-1];
        end
    end
endmodule
