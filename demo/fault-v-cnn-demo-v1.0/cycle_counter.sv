    // Start on accepted first kernel fetch, stop on accepted end-boundary fetch.
    // Count includes start edge, excludes end edge, exactly as tb_applications.
    // Invalid, incomplete or saturated counter never publishes a valid count.
    wire bench_fetch;
    wire [31:0] bench_addr;
    wire [31:0] bench_start=run[4] ? @STREAM_START@ : (run[3] ? @CUSTOM_START@ : @RV_START@);
    wire [31:0] bench_end=run[4] ? @STREAM_END@ : (run[3] ? @CUSTOM_END@ : @RV_END@);
    reg bench_active=0,bench_done=0;
    reg [18:0] bench_count=0;
    wire [18:0] bench_cycles=bench_done ? bench_count : 19'b0;
    always @(posedge clk) begin
        if(rst) begin bench_active<=0;bench_done<=0;bench_count<=0;end
        else if(bench_fetch && bench_addr==bench_start && !bench_active && !bench_done) begin
            bench_active<=1;bench_count<=19'd1;
        end else if(bench_active) begin
            if(bench_fetch && bench_addr==bench_end) begin
                bench_active<=0;bench_done<=1;
            end else if(bench_count!=19'h7ffff) bench_count<=bench_count+1'b1;
        end
    end
