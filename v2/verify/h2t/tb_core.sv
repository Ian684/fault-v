`timescale 1ns/1ps
// One or more boot images. Each header is: name imem_words dmem_words cycle_limit.
module tb_core;
    import fault_v_pkg::*;
    bit clk, rst=1, boot_valid;
    logic [31:0] boot_addr,boot_wdata;
    always #5 clk=~clk;
    fault_v_soc dut(.clk,.rst,.boot_valid,.boot_addr,.boot_wdata,.boot_wstrb(4'hf),
                    .gpio_in(2'b0),.sin_valid(1'b0),.sin_data(32'b0));

    `define CPU dut.u_cpu
    `define CSR dut.u_cpu.u_csr
    wire ld=dut.retire_valid && `CPU.instr_class==IC_LOAD;
    wire st=dut.retire_valid && `CPU.instr_class==IC_STORE;
    wire [3:0] mask=(`CPU.mem_size==MEM_BYTE ? 4'd1 : `CPU.mem_size==MEM_HALF ? 4'd3 : 4'd15)
                    << `CPU.aluout[1:0];
    wire event_now=`CPU.halt_event;
    wire fetch_fault=event_now && `CPU.event_cause==HALT_FETCH_ACCESS;
    wire irq=`CPU.interrupt_event;
    integer trace,images,ni,nd,limit,order,cycle;
    string label_name;
    always @(posedge clk) begin
        if (rst) begin order<=0; cycle<=0; end
        else begin
            cycle<=cycle+1;
            if (dut.retire_valid || event_now) begin
                $fwrite(trace,"%0d %08h %08h %0d %0d %08h %08h %h %h %08h %08h ",
                    order,event_now ? `CPU.event_pc : dut.retire_pc,
                    irq || fetch_fault ? 32'b0 : dut.retire_instruction,`CSR.priv_m ? 3 : 0,
                    dut.retire_rd_addr,dut.retire_rd_data,(ld||st) ? dut.c_req_addr : 32'b0,
                    ld ? mask : 4'b0,st ? dut.c_req_wstrb : 4'b0,
                    ld ? `CPU.mdr : 32'b0,st ? dut.c_req_wdata : 32'b0);
                $fwrite(trace,"%b %08h %08h %08h %b %08h %b ",
                    event_now && !irq,event_now && !irq ? `CPU.cause : 0,
                    event_now ? `CPU.event_pc : 0,event_now ? `CPU.tval : 0,
                    irq,irq ? `CPU.cause : 0,`CPU.halt_mode);
                if (`CPU.trap)
                    $fwrite(trace,"341=%08h,342=%08h,343=%08h,300=%08h",
                        `CPU.event_pc,`CPU.cause,`CPU.tval,`CSR.entry_status);
                else if (dut.retire_valid && `CPU.mret) $fwrite(trace,"300=%08h",`CSR.return_status);
                else if (`CSR.write_en) $fwrite(trace,"%03h=%08h",`CSR.addr,`CSR.written_value);
                else $fwrite(trace,"-");
                $fwrite(trace,"\n");
                $display("EVENT %0d %0d %h %h %h",order,cycle,`CSR.mcycle,`CSR.minstret,dut.mtime);
                order<=order+1;
            end
            if (dut.c_req_valid) $display("BUS %0d %h",cycle,dut.c_req_addr);
            if (dut.imem_req_valid && dut.pc>=32'h4000 && !`CPU.halt_mode) $fatal(1,"fetch escaped");
            if (`CPU.wfi && dut.state==ST_DECODE) $display("WAIT %0d %b",cycle,`CPU.wake);
            if (`CPU.wake && `CSR.mstatus[3]) $display("PENDING %0d",cycle);
            if (dut.seq_busy) $display("BUSY %0d",cycle);
            if (`CSR.mcycle=='1) $display("CYCLE_WRAP %0d",cycle);
            if (dut.mtime=='1) $display("TIME_WRAP %0d",cycle);
            if (cycle==0 && {dut.mtip,dut.msip,dut.mtime,dut.u_clint.mtimecmp}!=={2'b10,128'b0})
                $fatal(1,"CLINT reset");
        end
    end
    always @(negedge clk) if (!rst) begin
        if (`CSR.mcycle===0 && cycle>0) $display("CYCLE_ZERO %0d",cycle);
        if (dut.mtime===0 && cycle>0) $display("TIME_ZERO %0d",cycle);
        if (dut.trap_seen && dut.state==ST_FETCH && !`CPU.mem_pending)
            $display("DEBUG %h %h %h %h",dut.trap_cause,dut.halt_cause,dut.fault_pc,dut.fault_addr);
    end

    initial begin
        images=$fopen("images.txt","r");
        if (!images) $fatal(1,"missing images");
        @(negedge clk);
        while ($fscanf(images,"%s %d %d %d",label_name,ni,nd,limit)==4) begin
            $display("BEGIN %s",label_name);
            trace=$fopen({label_name,".trace"},"w");
            if (!trace) $fatal(1,"trace");
            rst=1;
            repeat(3) @(negedge clk);
            boot_valid=1;
            for (int i=0;i<ni+nd;i++) begin
                boot_addr=i<ni ? i*4 : 32'h10000000+(i-ni)*4;
                if ($fscanf(images,"%h",boot_wdata)!=1) $fatal(1,"bad image");
                @(posedge clk);
                if (!dut.boot_ready) $fatal(1,"boot");
                @(negedge clk);
            end
            boot_valid=0;
            repeat(3) @(negedge clk);
            rst=0;
            while (!dut.halted && cycle<limit) @(negedge clk);
            if (!dut.halted) $fatal(1,"timeout %s pc=%h",label_name,dut.pc);
            $display("HALT %0d %h %h %h %h %h %h %h %h",dut.halt_cause,dut.fault_pc,dut.fault_addr,
                `CSR.mepc,`CSR.mcause,`CSR.mtval,`CSR.mstatus,`CSR.minstret,dut.program_status);
            $fclose(trace);
            rst=1;
        end
        $display("COMPLETE");
        $finish;
    end
endmodule
