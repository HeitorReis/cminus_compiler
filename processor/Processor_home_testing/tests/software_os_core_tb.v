`timescale 1ns/1ps
`include "software_os_config.vh"

module software_os_divider_tb;
    reg clock=0, reset=1, start=0;
    reg signed [31:0] a=0,b=1;
    wire done;
    wire [31:0] quotient;
    integer i,j,cases=0,cycles;
    reg [31:0] expected;
    always #10 clock=~clock;
    software_os_divider dut(clock,reset,start,a,b,done,quotient);
    task check;
        input signed [31:0] lhs,rhs;
        begin
            @(negedge clock); a=lhs; b=rhs;
            if(lhs==32'sh80000000 && rhs==-1) expected=32'h80000000;
            else expected=lhs/rhs;
            start=1;
            @(negedge clock); start=0; cycles=0;
            while(!done && cycles<35) begin @(negedge clock); cycles=cycles+1; end
            if(!done || quotient!==expected)
                $fatal(1,"DIV %0d/%0d = %h expected %h",lhs,rhs,quotient,expected);
            cases=cases+1;
        end
    endtask
    initial begin
        #41 reset=0;
        for(i=-17;i<=17;i=i+1)
            for(j=-3;j<=3;j=j+1) if(j!=0) check(i,j);
        check(32'h80000000,-1); check(32'h80000000,1);
        check(32'h80000000,32'h80000000); check(32'h7fffffff,-1);
        check(32'h7fffffff,32'h80000000); check(-1,32'h80000000);
        $display("PASS: iterative DIV %0d signed cases",cases); $finish;
    end
endmodule

module software_os_core_tb #(parameter CPU_HALF_PERIOD_NS=5000);
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    // Keep both CPU phases much longer than the registered ROM/RAM reads.
    always #(CPU_HALF_PERIOD_NS) clock=~clock;
    reg rx_valid=0, tx_ready=1;
    reg [31:0] rx_data=32'hffffffff;
    wire rx_ready, tx_valid;
    wire [31:0] tx_data, pc, output_value;
    integer polls=0, received=0, transmitted=0, transfers=0, rejected=0;
    integer i, saved_base, loaded_base;
    reg pending_context=0, check_flags=0;
    reg [31:0] snapshot [0:34];
    reg [31:0] before_ram [0:2047];
    reg [31:0] expected_pc, held_pc;
    reg [3:0] expected_flags;

    integrated #(.SOFTWARE_OS(1), .ROM_MIF(""), .ROM_HEX(`SOFTWARE_OS_ROM),
        .DATA_HEX(`SOFTWARE_OS_RAM)) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0),
        .write_condition(), .output0(), .output1(), .output2(output_value), .output3(), .pc(pc),
        .test0(), .test1(), .test2(), .test3(),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready)
    );

    always @(posedge fast_clock) if (!reset) begin
        if (rx_ready) begin
            polls=polls+1;
            if (rx_valid) begin
                received=received+1;
                rx_valid<=0;
                if (received==1) begin rx_valid<=1; rx_data<=32'h89abcdef; end
            end
            else if (polls==1) rx_valid<=1;
        end
        if (tx_valid && tx_ready) begin
            if (tx_data!==32'd88) $fatal(1,"wrong TX word %h",tx_data);
            transmitted=transmitted+1;
            tx_ready<=0;
        end
    end

    // Snapshot before any assist writes, using the full original register bank.
    always @(posedge clock) if (!reset && !dut.os_busy && dut.write_condition &&
        dut.current_instr_code[27:20]==8'h81) begin
        pending_context=1;
        held_pc=pc;
        saved_base=dut.rh_value;
        loaded_base=dut.ro_value;
        for (i=0;i<32;i=i+1) snapshot[i]=dut.integrated3.regBank[i];
        snapshot[32]=pc+1;
        snapshot[33]=dut.integrated3.LinkRegister;
        snapshot[34]={28'd0,dut.current_flags};
        for (i=0;i<2048;i=i+1) before_ram[i]=dut.integrated6.ram[i];
    end

    always @(negedge fast_clock) if (!reset && pending_context && dut.os_resume) begin
        if (dut.os_restore_flags) begin
            for (i=0;i<35;i=i+1)
                if (dut.integrated6.ram[saved_base+i]!==snapshot[i])
                    $fatal(1,"CTX save %0d word %0d mismatch",saved_base,i);
            for (i=0;i<32;i=i+1)
                if (dut.integrated3.regBank[i]!==dut.integrated6.ram[loaded_base+i])
                    $fatal(1,"CTX restore r%0d mismatch",i);
            if (dut.integrated3.LinkRegister!==dut.integrated6.ram[loaded_base+33])
                $fatal(1,"dedicated link was not restored");
            expected_pc=dut.integrated6.ram[loaded_base+32];
            expected_flags=dut.integrated6.ram[loaded_base+34];
            check_flags=1;
        end else begin
            for (i=0;i<2048;i=i+1)
                if (dut.integrated6.ram[i]!==before_ram[i])
                    $fatal(1,"invalid CTX mutated RAM word %0d",i);
            if (dut.integrated3.regBank[0]!==32'hfffffff2)
                $fatal(1,"invalid CTX did not return -14");
            for (i=1;i<32;i=i+1)
                if (dut.integrated3.regBank[i]!==snapshot[i])
                    $fatal(1,"invalid CTX clobbered r%0d",i);
            if (dut.integrated3.LinkRegister!==snapshot[33] ||
                {28'd0,dut.current_flags}!==snapshot[34])
                $fatal(1,"invalid CTX changed link/flags");
            if (dut.os_pc!==snapshot[32]) $fatal(1,"invalid CTX did not advance PC");
            rejected=rejected+1;
        end
        pending_context=0;
    end

    always @(negedge clock) if (!reset) begin
        if (dut.os_resume && check_flags) begin
            #1;
            if (pc!==expected_pc || dut.current_flags!==expected_flags)
                $fatal(1,"CTX PC/flags did not retire atomically");
            transfers=transfers+1;
            check_flags=0;
        end else if (pending_context && !dut.os_resume) begin
            #1;
            if (pc!==held_pc) $fatal(1,"PC moved during context transfer");
        end
    end

    task expect_register(input integer index, input [31:0] value);
        if (dut.integrated3.regBank[index]!==value)
            $fatal(1,"r%0d: got %h expected %h",index,dut.integrated3.regBank[index],value);
    endtask

    initial begin
        repeat (4) @(negedge clock);
        reset=0;
        wait (pc==`SOFTWARE_OS_FINISH);
        repeat (4) @(negedge fast_clock);
        // The original OUT also writes its Rd field (r0 in this fixture).
        expect_register(0,88);
        expect_register(3,-5); expect_register(4,-20);
        expect_register(6,77); expect_register(7,88); expect_register(9,-20);
        expect_register(11,88); expect_register(12,32'hffffffff);
        expect_register(13,1); expect_register(14,0);
        expect_register(15,32'hffffffff); expect_register(16,32'h89abcdef);
        expect_register(21,0); expect_register(22,1); expect_register(23,1);
        expect_register(24,0); expect_register(25,32'hffffffff);
        expect_register(28,99); expect_register(29,2047); expect_register(31,2047);
        if (dut.integrated3.LinkRegister!==`SOFTWARE_OS_LINK || dut.current_flags!==4'd2)
            $fatal(1,"main link/flags were not preserved");
        if (dut.integrated6.ram[110]!==2047 || dut.integrated6.ram[120]!==1279 ||
            dut.integrated6.ram[121]!==1535 || dut.integrated6.ram[122]!==1791)
            $fatal(1,"software-selected contexts did not resume their own stacks");
        if (transfers!=8 || rejected!=5 || polls!=4 || received!=2 || transmitted!=1)
            $fatal(1,"counts ctx=%0d invalid=%0d polls=%0d rx=%0d tx=%0d",
                   transfers,rejected,polls,received,transmitted);
        if (output_value!==88) $fatal(1,"legacy OUT failed");
        $display("PASS: software OS original datapath: 8 full 35-word contexts, 5 invalid, four stacks, RX/TX/AVAIL including FFFFFFFF data, DIV/MUL, flags and RAM");
        $finish;
    end
    initial begin #5000000; $fatal(1,"original datapath timed out at PC %0d",pc); end
endmodule

module software_os_top_tb;
    reg clock=0, reset_n=0;
    always #10 clock=~clock;
    SoftwareOS #(.ROM_HEX(`SOFTWARE_OS_ROM), .DATA_HEX(`SOFTWARE_OS_RAM),
        .CPU_HALF_PERIOD(25)) dut(
        .CLOCK_50(clock), .RESET_N(reset_n), .SPI_SCK(1'b0),
        .SPI_MOSI(1'b0), .SPI_CS_N(1'b1), .SPI_MISO(), .LED(), .DIG(), .SEG()
    );
    initial begin
        // Reset holds the CPU clock low; PC and flags must still initialize.
        #100;
        if (dut.core.pc!==0 || dut.core.current_flags!==0)
            $fatal(1,"top reset depends on an absent CPU edge");
        reset_n=1;
        wait (dut.core.integrated3.regBank[6]===32'd77);
        #80; reset_n=0;
        #100;
        if (dut.core.pc!==0 || dut.core.current_flags!==0 ||
            dut.core.integrated3.regBank[6]!==0)
            $fatal(1,"top warm reset did not reset architectural state");
        reset_n=1;
        wait (dut.core.integrated3.regBank[6]===32'd77);
        $display("PASS: software OS top original core, SPI FIFO ports and cold/warm reset");
        $finish;
    end
    initial begin #1000000; $fatal(1,"top reset/boot timed out"); end
endmodule
