`timescale 1ns/1ps
// Instruction fetch of the pipelined core: sequential requests ahead of the decoder, a queue of DEPTH words, and the program counter of the
// word at its head. A response that finds the queue empty is offered in the same cycle. After a jump the responses still under way are dropped.
module h2t_fetch #(parameter int DEPTH = 4) (
    input  logic        clk, rst, stop,
    output logic        req_valid,
    input  logic        req_ready,
    output logic [31:0] req_addr,
    input  logic        rsp_valid, rsp_err,
    input  logic [31:0] rsp_data,
    output logic        valid, err,               // word at the head
    output logic [31:0] insn, pc,                 // pc is also right while valid = 0
    input  logic        take,
    input  logic        jump,                     // the request for the target goes out in the same cycle
    input  logic [31:0] target,
    input  logic        late,                     // trap entry and mret: one cycle later, so CSR logic does not reach the memory
    input  logic [31:0] late_target
);
    localparam int B = $clog2(DEPTH);
    logic [32:0] queue [DEPTH];
    logic [B-1:0] head, tail;
    logic [B:0] count;
    logic [B+1:0] flying, drop;                   // requests without a response; the oldest `drop` of them belong to an abandoned path
    logic [31:0] next;
    wire fire = req_valid && req_ready, keep = rsp_valid && drop == 0, push = keep && !(take && count == 0);
    wire [B+1:0] left = flying - (B+2)'(rsp_valid);
    assign req_addr = jump ? target : next;
    assign req_valid = !rst && !stop && flying < (B+2)'(DEPTH + 2) && (jump || (flying - drop) + (B+2)'(count) < (B+2)'(DEPTH));
    assign valid = count != 0 || keep;
    assign {err, insn} = count != 0 ? queue[head] : {rsp_err, rsp_data};
    always_ff @(posedge clk) begin
        if (rst) begin head <= 0; tail <= 0; count <= 0; flying <= 0; drop <= 0; next <= 0; pc <= 0; end
        else begin
            flying <= left + (B+2)'(fire);
            if (push) begin queue[tail] <= {rsp_err, rsp_data}; tail <= tail + 1'b1; end
            if (take && count != 0) head <= head + 1'b1;
            count <= count + (B+1)'(push) - (B+1)'(take && count != 0);
            if (rsp_valid && drop != 0) drop <= drop - 1'b1;
            if (take) pc <= pc + 32'd4;
            if (fire) next <= req_addr + 32'd4;
            if (jump) begin
                pc <= target; count <= 0; head <= tail; drop <= left;
                if (push) tail <= tail;
                if (!fire) next <= target;
            end
            if (late) begin pc <= late_target; next <= late_target; count <= 0; head <= tail; if (push) tail <= tail; drop <= left + (B+2)'(fire); end
        end
    end
endmodule
