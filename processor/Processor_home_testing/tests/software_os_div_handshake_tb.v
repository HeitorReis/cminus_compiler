`timescale 1ns/1ps
module software_os_div_handshake_tb #(parameter HALF_NS=5000);
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    always #(HALF_NS) clock=~clock;
    wire [31:0] pc;
    integer i, starts=0, commits=0, reset_phase;
    reg watching=0;
    reg [31:0] saved_pc, saved_dest;
    reg [4:0] dest;
    reg [3:0] saved_flags;
    integrated #(.SOFTWARE_OS(1), .ROM_MIF("")) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0),
        .write_condition(), .output0(), .output1(), .output2(), .output3(),
        .pc(pc), .test0(), .test1(), .test2(), .test3(),
        .rx_valid(1'b0), .rx_data(32'd0), .rx_ready(),
        .tx_valid(), .tx_data(), .tx_ready(1'b1));
    function [31:0] ins;
        input [3:0] op;
        input [4:0] rd,rh;
        input [9:0] operand;
        input imm,s;
        input [3:0] cond;
        begin ins={cond,2'b00,imm,s,op,rd,rh,operand}; end
    endfunction
    always @(posedge fast_clock) begin
        if (reset) begin watching=0; starts=0; commits=0; end
        else if (dut.software_division.start) begin
            if (pc==3) $fatal(1,"false predicate started DIV");
            starts=starts+1;
            watching=1;
            saved_pc=pc;
            dest=dut.rd_addr;
            saved_dest=dut.integrated3.regBank[dest];
            saved_flags=dut.current_flags;
        end
    end
    always @(negedge fast_clock) if (!reset && watching) begin
        if (dut.software_division.phase==1 || dut.software_division.phase==2) begin
            if (pc!==saved_pc || dut.integrated3.regBank[dest]!==saved_dest ||
                dut.current_flags!==saved_flags)
                $fatal(1,"premature retirement pc=%0d phase=%0d",pc,dut.software_division.phase);
        end
        if (pc!=saved_pc) begin commits=commits+1; watching=0; end
    end
    task check_result;
        begin
            wait(pc==12);
            repeat(3) @(negedge fast_clock);
            if (starts!=7 || commits!=7) $fatal(1,"DIV counts start=%0d commit=%0d reset_phase=%0d regs=%h/%h/%h/%h/%h/%h/%h flags=%h",starts,commits,reset_phase,dut.integrated3.regBank[1],dut.integrated3.regBank[2],dut.integrated3.regBank[4],dut.integrated3.regBank[5],dut.integrated3.regBank[6],dut.integrated3.regBank[7],dut.integrated3.regBank[8],dut.current_flags);
            if (dut.integrated3.regBank[1]!==-32'd9 || dut.integrated3.regBank[2]!==3 ||
                dut.integrated3.regBank[4]!==0 || dut.integrated3.regBank[5]!==-32'd2 ||
                dut.integrated3.regBank[6]!==1 || dut.integrated3.regBank[7]!==-32'd3 ||
                dut.integrated3.regBank[8]!==17 || dut.current_flags!==0)
                $fatal(1,"DIV predicate/in-place/immediate/flags result mismatch");
        end
    endtask
    initial begin
        for(i=0;i<4096;i=i+1) dut.integrated2.rom[i]=32'h0e000000;
        dut.integrated2.rom[0]=ins(8,1,0,-36,1,0,0);
        dut.integrated2.rom[1]=ins(8,2,0,4,1,0,0);
        dut.integrated2.rom[2]=ins(1,3,2,4,1,1,0);
        dut.integrated2.rom[3]=ins(3,1,1,2<<5,0,1,2);
        dut.integrated2.rom[4]=ins(3,1,1,2<<5,0,1,1);
        dut.integrated2.rom[5]=ins(3,2,1,-3,1,1,5);
        dut.integrated2.rom[6]=ins(3,4,1,2<<5,0,0,3);
        dut.integrated2.rom[7]=ins(3,4,4,11,1,1,0);
        dut.integrated2.rom[8]=ins(3,5,1,4,1,0,1);
        dut.integrated2.rom[9]=ins(3,6,2,3,1,1,1);
        dut.integrated2.rom[10]=ins(3,7,1,2<<5,0,0,2);
        dut.integrated2.rom[11]=ins(0,8,7,20,1,0,0);
        reset_phase=0;
        #103 reset=0;
        check_result();
        for(reset_phase=1;reset_phase<=3;reset_phase=reset_phase+1) begin
            reset=1; #103 reset=0;
            wait(dut.software_division.phase==reset_phase);
            #7 reset=1;
            #107;
            if(pc!==0 || dut.current_flags!==0 || dut.software_division.phase!==0 ||
               dut.software_division.divide.busy!==0 || dut.software_division.divide.done!==0)
                $fatal(1,"DIV reset failed in phase %0d",reset_phase);
            for(i=0;i<32;i=i+1)
                if(dut.integrated3.regBank[i]!==0) $fatal(1,"register leaked across reset");
            reset=0;
            check_result();
        end
        $display("PASS REVIEW DIV handshake predicates/in-place/immediates/flags and WAIT/READY/COMMIT reset half=%0d",HALF_NS);
        $finish;
    end
    initial begin #10000000; $fatal(1,"review watchdog pc=%0d phase=%0d",pc,dut.software_division.phase); end
endmodule
