`timescale 1ns/1ps
module preempt_os_control_tb;
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    always #400 clock=~clock;
    wire [31:0] pc;
    integer k=0, i, j, finish_pc, checked=0, held_pc, destination, pending=0;
    reg [31:0] expected[0:8191], expected_map[0:8191], expected_save[0:8191], expected_kernel[0:8191];
    reg [31:0] expect_cache_data[0:8191];
    integer expect_cache_addr[0:8191];
    reg marked[0:8191];
    reg [31:0] regs[0:31], ram[0:3071], cache[0:511], saved_link;
    reg [3:0] saved_flags;
    reg [31:0] current_map=0, current_save=0, current_kernel=0;
    integrated #(.PREEMPT_OS(1), .PREEMPT_QUANTUM(1), .ROM_MIF("")) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0), .pc(pc),
        .write_condition(), .output0(), .output1(), .output2(), .output3(),
        .test0(), .test1(), .test2(), .test3(),
        .rx_valid(1'b1), .rx_data(32'hfedcba98), .rx_ready(),
        .tx_valid(), .tx_data(), .tx_ready(1'b1));
    function [31:0] ins(input integer kind,op,rd,rh,operand,input integer imm=0,sf=0,cond=0);
        ins=(cond<<28)|(kind<<26)|(imm<<25)|(sf<<24)|(op<<20)|
            (rd<<15)|(rh<<10)|(operand&1023);
    endfunction
    task emit(input [31:0] word); dut.integrated2.rom[k++]=word; endtask
    task mov(input integer regno,value);
        integer rest,part;
        begin
            part=value>511 ? 511 : value; emit(ins(0,8,regno,0,part,1));
            rest=value-part;
            while(rest>0) begin
                part=rest>511 ? 511 : rest;
                emit(ins(0,0,regno,regno,part,1)); rest=rest-part;
            end
        end
    endtask
    task check(input [31:0] word,value,input integer changed_cache=-1,
               input [31:0] cache_data=0);
        begin
            marked[k]=1; expected[k]=value;
            expected_map[k]=current_map; expected_save[k]=current_save;
            expected_kernel[k]=current_kernel;
            expect_cache_addr[k]=changed_cache; expect_cache_data[k]=cache_data;
            emit(word);
        end
    endtask
    always @(posedge fast_clock) if(!reset && dut.software_extensions.extensions.cpu_rise &&
        dut.software_extensions.extensions.state==0 && marked[pc]) begin
        pending=1; held_pc=pc;
        destination=dut.current_instr_code[23:20]==9 ? dut.rd_addr : 0;
        if(dut.current_instr_code[23:20]==10 && dut.current_instr_code[25:24]==0 &&
            dut.current_instr_code[14:0]<3072) destination=dut.rd_addr;
        // Old FIFO instructions have their own Rd result contract.
        if(dut.current_instr_code[23:20]>=2 && dut.current_instr_code[23:20]<=4)
            destination=dut.rd_addr;
        for(j=0;j<32;j=j+1) regs[j]=dut.integrated3.regBank[j];
        for(j=0;j<3072;j=j+1) ram[j]=dut.integrated6.ram[j];
        for(j=0;j<512;j=j+1) cache[j]=dut.integrated2.preempt_cache.words[j];
        saved_link=dut.integrated3.LinkRegister; saved_flags=dut.current_flags;
    end
    always @(negedge fast_clock) if(!reset && pending && dut.os_resume) begin
        for(j=0;j<32;j=j+1)
            if(dut.integrated3.regBank[j] !== (j==destination ? expected[held_pc] : regs[j]))
                $fatal(1,"control PC=%0d r%0d got=%h expected=%h",held_pc,j,
                    dut.integrated3.regBank[j],j==destination ? expected[held_pc] : regs[j]);
        if(dut.integrated3.LinkRegister!==saved_link || dut.current_flags!==saved_flags ||
           dut.os_pc!==held_pc+1 || dut.os_restore_flags)
            $fatal(1,"control changed PC/link/flags");
        for(j=0;j<3072;j=j+1)
            if(dut.integrated6.ram[j]!==ram[j]) $fatal(1,"control changed RAM %0d",j);
        for(j=0;j<512;j=j+1)
            if(dut.integrated2.preempt_cache.words[j] !==
                (j==expect_cache_addr[held_pc] ? expect_cache_data[held_pc] : cache[j]))
                $fatal(1,"control changed wrong cache address %0d PC=%0d",j,held_pc);
        if(dut.mapped_base!==expected_map[held_pc] ||
           dut.software_extensions.extensions.armed_save!==expected_save[held_pc] ||
           dut.software_extensions.extensions.armed_kernel!==expected_kernel[held_pc])
            $fatal(1,"control mutated configuration PC=%0d",held_pc);
        checked=checked+1; pending=0;
    end
    initial begin
        for(i=0;i<8192;i=i+1) begin
            dut.integrated2.rom[i]=ins(3,0,0,0,0,1); marked[i]=0;
        end
        for(i=0;i<3072;i=i+1) dut.integrated6.ram[i]=32'h76543210+i;
        dut.integrated6.ram[600]=32'hfedcba98;
        for(i=0;i<512;i=i+1) dut.integrated2.preempt_cache.words[i]=32'hbad00000+i;
        mov(1,100); mov(2,200);
        current_save=100; current_kernel=200; check(ins(2,5,0,1,2<<5),0);
        for(i=1;i<=10;i=i+1) begin
            mov(1,1536+(i-1)*96); current_map=1536+(i-1)*96;
            check(ins(2,6,0,1,0),0);
        end
        for(i=0;i<7;i=i+1) begin
            case(i)
                0: mov(1,-1); 1: mov(1,0); 2: mov(1,1535); 3: mov(1,1537);
                4: mov(1,2401); 5: mov(1,2496); 6: mov(1,3072);
            endcase
            check(ins(2,6,0,1,0),-32'd14);
        end
        // Last legal context base, invalid overflow, overlap and exact alias.
        mov(1,3037); mov(2,0); current_save=3037; current_kernel=0;
        check(ins(2,5,0,1,2<<5),0);
        mov(1,3038); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(1,-1); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(1,100); mov(2,101); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(2,100); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(2,-1); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(2,3038); check(ins(2,5,0,1,2<<5),-32'd14);
        mov(2,200); current_save=100; current_kernel=200;
        check(ins(2,5,0,1,2<<5),0);
        // Cache data travels through all32 bits of Ro. Offset doesn't wrap.
        mov(3,600); emit(ins(1,1,2,0,3<<5));
        mov(1,0); check(ins(2,7,0,1,2<<5),0,0,32'hfedcba98);
        mov(1,511); check(ins(2,7,0,1,2<<5),0,511,32'hfedcba98);
        mov(1,512); check(ins(2,7,0,1,2<<5),-32'd14);
        mov(1,-1); check(ins(2,7,0,1,2<<5),-32'd14);
        // Noncanonical fields must not install/rearm/map or transfer context.
        check(ins(2,5,1,1,2<<5),-32'd22);
        check(ins(2,5,0,1,(2<<5)|1),-32'd22);
        check(ins(2,6,0,1,2<<5),-32'd22);
        check(ins(2,7,0,1,2<<5,1),-32'd22);
        check(ins(2,7,0,1,2<<5,0,1),-32'd22);
        check(ins(2,8,0,1,2<<5),-32'd22); // trap is user-only
        check(ins(2,1,0,1,(2<<5)|1),-32'd22);
        check(ins(2,0,0,0,0),-32'd22);
        check(ins(2,15,0,0,0),-32'd22);
        check(ins(2,9,15,0,0),0);
        check(ins(2,9,0,1,0),-32'd22);
        check(ins(2,2,14,0,0),32'hfedcba98);
        check(ins(2,3,13,1,0),1);
        check(ins(2,4,12,0,0),1);
        // LIT uses the absolute15-bit physical address, returns in Rd, and
        // shares the synchronous context RAM read port without modifying flags.
        emit(ins(0,1,8,8,1,1,1));
        check(ins(2,10,17,0,0),32'h76543210);
        check(ins(2,10,18,0,0)|3071,32'h76543e0f);
        check(ins(2,10,0,0,0)|1535,32'h7654380f);
        check(ins(2,10,19,0,0)|600,32'hfedcba98);
        check(ins(2,10,17,0,0)|3072,-32'd14);
        check(ins(2,10,17,0,0)|32767,-32'd14);
        check(ins(2,10,17,0,0,1),-32'd22);
        mov(17,77); emit(ins(2,10,17,0,0,0,0,1)); // false EQ must not read/write
        mov(1,3038); mov(2,0); check(ins(2,1,0,1,2<<5),-32'd14);
        mov(1,3037); mov(2,3038); check(ins(2,1,0,1,2<<5),-32'd14);
        mov(1,-1); mov(2,0); check(ins(2,1,0,1,2<<5),-32'd14);
        mov(1,100); mov(2,101); check(ins(2,1,0,1,2<<5),-32'd14);
        // Kernel physical addresses include both reserved stack tops.
        mov(3,3071); mov(4,87); emit(ins(1,0,0,4,3<<5)); emit(ins(1,1,5,0,3<<5));
        mov(3,2783); emit(ins(1,0,0,4,3<<5)); emit(ins(1,1,6,0,3<<5));
        mov(1,3037); emit(ins(2,1,0,1,1<<5)); // full35-word frame ends at3071
        finish_pc=k; emit(ins(3,0,0,0,0,1));
        repeat(3) @(negedge clock); #3 reset=0;
        wait(pc==finish_pc); repeat(4) @(negedge fast_clock);
        if(checked!=55 || dut.user_mode || dut.software_extensions.extensions.user_boundaries!==0 ||
           dut.integrated3.regBank[5]!==87 || dut.integrated3.regBank[6]!==87 ||
           dut.integrated3.regBank[17]!==77 || dut.integrated6.ram[3037+32]!==finish_pc)
            $fatal(1,"control/kernel counts=%0d",checked);
        $display("PASS PREEMPT controls:55 canonical/status/bounds/no-mutation/LIT checks;10 slots;last35-word frame;kernel RAM3072 unpreempted");
        $finish;
    end
    initial begin #3000000; $fatal(1,"control watchdog PC=%0d",pc); end
endmodule
