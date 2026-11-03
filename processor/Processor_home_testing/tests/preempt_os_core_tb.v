`timescale 1ns/1ps
// Native instruction fixtures on the original datapath, not a scheduler model.
// TEST 0 nested non-yield workload, 1 DIV boundaries, 2 blocking/resume,
// 3..23/26 protection,24 false predicates,25 virtual pointers across a fork copy.
module preempt_os_core_tb #(parameter TEST=0, HALF_NS=400, QUANTUM=7, SLOT=1);
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    always #(HALF_NS) clock=~clock;
    wire [31:0] pc;
    wire rx_ready, tx_valid;
    localparam BASE=1536+(SLOT-1)*96;
    integer i, k=0, n=0, entry=7, finish_pc, dispatch_pc, return_pc;
    integer timers=0, syscalls=0, faults=0, installs=0, divs=0;
    integer expected_fault_pc=8199, expected_stack_low=159;
    integer event_kind, save_at, load_at, pending=0, restoring=0;
    integer saved_mode, user_commits=0, last_committed_pc=0;
    reg [31:0] snapshot[0:34];
    reg [31:0] user_code[0:511];
    reg [31:0] saved_ram[0:3071];
    reg [31:0] expected_restore_pc;
    reg [3:0] expected_restore_flags;
    reg [31:0] fault_word;

    // PREEMPT_OS alone must select the software phase/commit implementations.
    integrated #(.PREEMPT_OS(1), .PREEMPT_QUANTUM(QUANTUM), .ROM_MIF("")) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'h77777777),
        .pc(pc), .write_condition(), .output0(), .output1(), .output2(), .output3(),
        .test0(), .test1(), .test2(), .test3(),
        .rx_valid(1'b1), .rx_data(32'habcdef01), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(), .tx_ready(1'b1));

    function [31:0] ins(input integer kind, op, rd, rh, operand,
                        input integer imm=0, sf=0, cond=0);
        ins=(cond<<28)|(kind<<26)|(imm<<25)|(sf<<24)|(op<<20)|
            (rd<<15)|(rh<<10)|(operand&1023);
    endfunction
    task emit(input [31:0] word);
        dut.integrated2.rom[k++]=word;
    endtask
    task mov(input integer regno, value);
        integer rest, part;
        begin
            part=value>511 ? 511 : value;
            emit(ins(0,8,regno,0,part,1));
            rest=value-part;
            while(rest>0) begin
                part=rest>511 ? 511 : rest;
                emit(ins(0,0,regno,regno,part,1)); rest=rest-part;
            end
        end
    endtask
    task u(input [31:0] word); user_code[n++]=word; endtask
    task umov(input integer regno,value); u(ins(0,8,regno,0,value,1)); endtask
    task utrap(input integer operation,argument);
        begin umov(1,operation); umov(2,argument); u(ins(2,8,0,1,2<<5)); end
    endtask
    task copy_context(input integer source_base,destination_base,words=35);
        integer loop_pc;
        begin
            mov(17,source_base); mov(18,destination_base); mov(19,words);
            loop_pc=k;
            emit(ins(1,1,24,0,17<<5)); emit(ins(1,0,0,24,18<<5));
            emit(ins(0,0,17,17,1,1)); emit(ins(0,0,18,18,1,1));
            emit(ins(0,1,19,19,1,1,1)); emit(ins(3,0,0,0,loop_pc-k,1,0,2));
        end
    endtask

    // Sample BEFORE the fast-clock commit. Snapshot every word, including r0,
    // compiler r28/r29/r31, the dedicated link and flags.
    always @(posedge fast_clock) if(!reset) begin
        if (dut.cache_write) installs=installs+1;
        if (dut.software_division.start && dut.user_mode) divs=divs+1;
        if (dut.user_mode && (rx_ready || tx_valid)) $fatal(1,"user touched FIFO");
        if (dut.user_mode && dut.software_extensions.extensions.cpu_rise &&
            dut.software_extensions.extensions.state==0 &&
            dut.software_extensions.extensions.exception) begin
            if(dut.division_busy) $fatal(1,"interrupted outstanding DIV");
            if(dut.store_reg_signal || dut.store_link_signal || dut.store_condition ||
                dut.update_output_reg_signal || !dut.flags_hold)
                $fatal(1,"normal commit enabled at exception PC=%0d",pc);
            event_kind=dut.software_extensions.extensions.fault ? 2 :
                (dut.software_extensions.extensions.syscall ? 1 : 0);
            for(i=0;i<32;i=i+1) snapshot[i]=dut.integrated3.regBank[i];
            snapshot[32]=pc+(event_kind==1);
            snapshot[33]=dut.integrated3.LinkRegister;
            snapshot[34]={28'd0,dut.current_flags};
            save_at=100; load_at=200; pending=1;
            for(i=0;i<3072;i=i+1) saved_ram[i]=dut.integrated6.ram[i];
            if(event_kind==0) begin
                timers=timers+1;
                if(dut.software_extensions.extensions.user_boundaries!=QUANTUM)
                    $fatal(1,"quantum units wrong");
            end else if(event_kind==1) syscalls=syscalls+1;
            else begin
                faults=faults+1;
                if(pc!=expected_fault_pc) $fatal(1,"fault PC=%0d expected=%0d",pc,expected_fault_pc);
            end
        end
        if(dut.user_mode && dut.software_extensions.extensions.cpu_rise &&
           !dut.os_block && dut.div_write) begin
            user_commits=user_commits+1; last_committed_pc=pc;
            if (dut.integrated3.regBank[29]<expected_stack_low)
                expected_stack_low=dut.integrated3.regBank[29];
        end
    end
    always @(negedge fast_clock) if(!reset && dut.os_resume && dut.os_restore_flags) begin
        if(pending) begin
            for(i=0;i<35;i=i+1)
                if(dut.integrated6.ram[save_at+i]!==snapshot[i])
                    $fatal(1,"snapshot word %0d mismatch got=%h expected=%h",i,
                        dut.integrated6.ram[save_at+i],snapshot[i]);
            if(dut.software_extensions.extensions.last_cause!==event_kind)
                $fatal(1,"cause mismatch");
            for(i=0;i<3072;i=i+1)
                if((i<save_at || i>save_at+34) && dut.integrated6.ram[i]!==saved_ram[i])
                    $fatal(1,"exception mutated unrelated RAM %0d",i);
            pending=0;
        end
        load_at=dut.software_extensions.extensions.load_base;
        for(i=0;i<32;i=i+1)
            if(dut.integrated3.regBank[i]!==dut.integrated6.ram[load_at+i])
                $fatal(1,"restore register %0d mismatch",i);
        if(dut.integrated3.LinkRegister!==dut.integrated6.ram[load_at+33])
            $fatal(1,"restore link mismatch");
        expected_restore_pc=dut.integrated6.ram[load_at+32];
        expected_restore_flags=dut.integrated6.ram[load_at+34];
        restoring=1;
    end
    always @(negedge clock) if(!reset && restoring && dut.os_resume) begin
        // PREEMPT_OS commits PC on the first CLOCK_50 edge that observes
        // this CPU edge; flags still commit at the CPU edge itself.
        @(posedge fast_clock);
        #1;
        if(pc!==expected_restore_pc || dut.current_flags!==expected_restore_flags)
            $fatal(1,"restore PC/flags mismatch");
        restoring=0;
    end

    initial begin
        for(i=0;i<8192;i=i+1) dut.integrated2.rom[i]=ins(3,0,0,0,0,1);
        for(i=0;i<3072;i=i+1) dut.integrated6.ram[i]=32'h5aa5c33c;
        for(i=0;i<512;i=i+1) user_code[i]=ins(3,0,0,0,0,1);
        for(i=0;i<35;i=i+1) dut.integrated6.ram[100+i]=i+32'h12340000;
        dut.integrated6.ram[100+32]=8192+entry;
        dut.integrated6.ram[100+33]=32'h98765432;
        dut.integrated6.ram[100+34]=2;
        dut.integrated6.ram[100+29]=159; dut.integrated6.ram[100+31]=159;
        n=entry;
        if(TEST==0) begin
            umov(5,64); umov(6,0); umov(7,65);
            u(ins(1,1,28,0,7<<5)); // pointer to return PC
            umov(7,66); u(ins(1,1,27,0,7<<5)); // pointer to outer function
            return_pc=n+1;
            u(ins(3,0,0,0,27<<5)); // compiler software call
            u(ins(0,0,6,6,1,1)); u(ins(1,0,0,6,5<<5));
            u(ins(0,1,9,6,20,1,1));
            u(ins(3,0,0,0,return_pc-1-n,1,0,5));
            utrap(3,77);
            dut.integrated6.ram[BASE+1]=8192+return_pc;
            dut.integrated6.ram[BASE+2]=8192+n;
            // 16-word outer frame +16-word inner frame reaches virtual128.
            u(ins(0,1,29,29,16,1));
            u(ins(1,0,0,28,29<<5));
            u(ins(0,8,31,0,29<<5));
            k=n; u(ins(3,8,0,0,0,1)); // patch BL to inner
            u(ins(1,1,28,0,29<<5));
            u(ins(0,0,29,29,16,1)); umov(31,159);
            u(ins(3,0,0,0,28<<5));
            user_code[k]=ins(3,8,0,0,n-k,1);
            u(ins(0,1,29,29,15,1));
            u(ins(0,1,8,6,1,1,1));
            u(ins(0,8,8,0,88,1,0,5));
            u(ins(1,0,0,8,29<<5));
            u(ins(0,8,31,0,29<<5));
            u(ins(0,0,29,29,15,1));
            u(ins(3,4,0,0,0)); // dedicated link return
        end else if(TEST==1) begin
            umov(1,-36); umov(2,4);
            u(ins(0,3,1,1,2<<5,0,1));
            umov(5,64); u(ins(1,0,0,1,5<<5));
            u(ins(0,3,2,1,-3,1,1));
            umov(5,65); u(ins(1,0,0,2,5<<5));
            utrap(3,71);
        end else if(TEST==2) begin
            utrap(2,0); // input blocks in software; later r0 is supplied by kernel
            umov(5,64); u(ins(1,0,0,0,5<<5));
            utrap(3,72);
        end else if(TEST==24) begin
            // Initial N=1,Z=0: forbidden operations and bad pointers under EQ
            // do not execute, while their CPU boundaries still consume quantum.
            u(ins(2,2,0,0,0,0,0,1));
            u(ins(0,9,8,0,0,0,0,1));
            u(ins(1,0,0,1,2<<5,0,0,1));
            u(ins(0,3,8,1,0,1,1,1));
            utrap(3,73);
        end else if(TEST==25) begin
            // Software fork copied the ENTIRE region to another slot. Virtual
            // global pointers, stack pointers and interior pointers stay valid.
            umov(5,64); u(ins(1,1,6,0,5<<5)); // a pointer to stack128
            u(ins(1,1,7,0,6<<5));
            u(ins(1,0,0,7,29<<5)); // [SP159] = stack value
            utrap(3,74);
        end else if(TEST==27) begin
            entry=511;
            dut.integrated6.ram[132]=8192+entry;
            dut.integrated6.ram[101]=3; dut.integrated6.ram[102]=75;
            n=511; u(ins(2,8,0,1,2<<5));
        end else if(TEST==28) begin
            umov(5,64); umov(6,0);
            u(ins(0,0,6,6,1,1)); u(ins(1,0,0,6,5<<5));
            u(ins(3,0,0,0,-2,1)); // infinite program with no trap/yield
        end else begin
            case(TEST)
                3: begin dut.integrated6.ram[102]=63; fault_word=ins(1,0,0,1,2<<5); end
                4: begin dut.integrated6.ram[102]=160; fault_word=ins(1,0,0,1,2<<5); end
                5: begin dut.integrated6.ram[102]=BASE; fault_word=ins(1,0,0,1,2<<5); end
                6: begin dut.integrated6.ram[102]=3072; fault_word=ins(1,0,0,1,2<<5); end
                7: begin dut.integrated6.ram[102]=32'hffffffff; fault_word=ins(1,1,8,0,2<<5); end
                8: fault_word=ins(2,1,0,1,2<<5);
                9: fault_word=ins(2,2,8,0,0);
                10: fault_word=ins(2,3,8,1,0);
                11: fault_word=ins(2,4,8,0,0);
                12: fault_word=ins(2,5,0,1,2<<5);
                13: fault_word=ins(2,6,0,1,0);
                14: fault_word=ins(2,7,0,1,2<<5);
                15: fault_word=ins(2,9,8,0,0);
                16: fault_word=ins(0,9,8,0,0);
                17: fault_word=ins(0,10,0,0,2<<5);
                18: begin // user branch into privileged kernel ROM
                    dut.integrated6.ram[102]=500;
                    fault_word=ins(3,0,0,0,2<<5); expected_fault_pc=500;
                    dut.integrated2.rom[500]=ins(2,7,0,1,2<<5);
                end
                19: begin
                    dut.integrated6.ram[102]=8704;
                    fault_word=ins(3,0,0,0,2<<5); expected_fault_pc=8704;
                end
                20: begin dut.integrated6.ram[102]=0; fault_word=ins(0,3,8,1,2<<5,0,1); end
                21: fault_word=ins(0,3,8,1,0,1,1);
                22: fault_word=ins(2,8,1,1,2<<5); // malformed trap
                23: begin dut.integrated6.ram[102]=63; fault_word=ins(1,1,8,0,2<<5); end
                26: fault_word=ins(2,10,8,0,0)|600; // kernel-only compact literal
            endcase
            u(fault_word);
        end

        // Kernel installs real instruction words via INSTALL, not hierarchical
        // writes into the cache. Kernel can address all3072 physical RAM words.
        k=0;
        mov(10,100); mov(11,200); emit(ins(2,5,0,10,11<<5));
        mov(12,BASE); emit(ins(2,6,0,12,0));
        mov(13,0); mov(14,1000); mov(15,n);
        dispatch_pc=k;
        emit(ins(1,1,16,0,14<<5)); emit(ins(2,7,0,13,16<<5));
        emit(ins(0,0,13,13,1,1)); emit(ins(0,0,14,14,1,1));
        emit(ins(0,1,15,15,1,1,1)); emit(ins(3,0,0,0,dispatch_pc-k,1,0,2));
        if(TEST==25) begin
            // A native software fork copy, including interior stack pointers.
            for(i=0;i<96;i=i+1)
                dut.integrated6.ram[(BASE==2400 ? 1536 : BASE+96)+i]=32'h70000000+i;
            dut.integrated6.ram[BASE==2400 ? 1536 : BASE+96]=128;
            dut.integrated6.ram[(BASE==2400 ? 1536 : BASE+96)+64]=32'hdecafbad;
            copy_context(BASE==2400 ? 1536 : BASE+96,BASE,96);
        end
        dispatch_pc=k;
        emit(ins(2,1,0,11,10<<5)); // save kernel; restore user chosen by software
        emit(ins(2,9,20,0,0));
        emit(ins(0,1,21,20,0,1,1));
        if(TEST!=28)
            emit(ins(3,0,0,0,dispatch_pc-k,1,0,1)); // timer => same chosen context
        if(TEST==2) begin
            // First syscall blocks. Run another user at a different entry with
            // MAP selecting its own slot, then provide first user's return r0.
            copy_context(100,400);
            mov(10,300); mov(12,BASE==2400 ? 1536 : BASE+96);
            emit(ins(2,6,0,12,0));
            emit(ins(2,1,0,11,10<<5));
            copy_context(400,100);
            mov(10,100); mov(12,BASE); emit(ins(2,6,0,12,0));
            mov(22,100); mov(23,123); emit(ins(1,0,0,23,22<<5));
            emit(ins(2,1,0,11,10<<5));
            emit(ins(2,9,20,0,0));
            // Peer program writes its own global then exits without touching
            // the blocked process. No timer needed during these two instrs.
            for(i=0;i<35;i=i+1) dut.integrated6.ram[300+i]=0;
            dut.integrated6.ram[300+32]=8192+500;
            dut.integrated6.ram[300+29]=159; dut.integrated6.ram[300+31]=159;
            dut.integrated6.ram[300+1]=3; dut.integrated6.ram[300+2]=0;
            dut.integrated6.ram[300+5]=64; dut.integrated6.ram[300+6]=99;
            user_code[500]=ins(1,0,0,6,5<<5);
            user_code[501]=ins(2,8,0,1,2<<5);
            // Installed by kernel below in an extra short native install pair.
        end
        finish_pc=k; emit(ins(3,0,0,0,0,1));
        for(i=0;i<n;i=i+1) dut.integrated6.ram[1000+i]=user_code[i];
        if(TEST==2) begin
            // Add peer cache installation before the initial dispatch.
            // Loader runs through512 words in this case, including peer entry.
            for(i=n;i<512;i=i+1) dut.integrated6.ram[1000+i]=user_code[i];
            // Find the loader's mov r15 and change its immediate to512 via511+1.
            // Use n=511 and peer at500..501: no extra instruction required.
            for(i=0;i<dispatch_pc;i=i+1)
                if(dut.integrated2.rom[i]===ins(0,8,15,0,n,1))
                    dut.integrated2.rom[i]=ins(0,8,15,0,511,1);
        end
        repeat(3) @(negedge clock); #3 reset=0;
        wait(pc==finish_pc); repeat(4) @(negedge fast_clock);
        if(TEST==28) begin
            if(timers!=1 || syscalls!=0 || faults!=0 || dut.integrated3.regBank[20]!==0 ||
                dut.integrated6.ram[BASE]!==333 || dut.integrated6.ram[132]!==8203)
                $fatal(1,"1000-boundary timer on infinite non-yield program failed");
        end else if((TEST>=3 && TEST<=23) || TEST==26) begin
            if(faults!=1 || syscalls!=0 || dut.integrated3.regBank[20]!==2)
                $fatal(1,"missing protection fault TEST=%0d",TEST);
            if(dut.integrated6.ram[100+32]!==expected_fault_pc)
                $fatal(1,"fault skipped unexecuted instruction");
            if(divs!=0 || dut.halt_temporarily_signal!==0)
                $fatal(1,"fault started divider/legacy wait");
        end else begin
            if(faults!=0 || syscalls==0 || dut.integrated3.regBank[20]!==1)
                $fatal(1,"normal workload faulted TEST=%0d",TEST);
            if(TEST==0 && (timers<10 || dut.integrated6.ram[BASE]!==20 ||
                dut.integrated6.ram[100+29]!==159 || dut.integrated6.ram[100+31]!==159 ||
                expected_stack_low!=128))
                $fatal(1,"nested/32-word stack/non-yield progress timers=%0d low=%0d counter=%h",timers,
                    expected_stack_low,dut.integrated6.ram[BASE]);
            if(TEST==1 && (divs!=2 || dut.integrated6.ram[BASE]!==-32'd9 ||
                dut.integrated6.ram[BASE+1]!==3)) $fatal(1,"DIV result/args mismatch");
            if(TEST==2 && (syscalls!=3 || dut.integrated6.ram[BASE]!==123 ||
                dut.integrated6.ram[BASE==2400 ? 1536 : BASE+96]!==99))
                $fatal(1,"blocking/resume or mapped peer isolation failed");
            if(TEST==25 && dut.integrated6.ram[BASE+95]!==32'hdecafbad)
                $fatal(1,"fork virtual stack pointer was not preserved");
        end
        // Loader writes each address exactly once; all32 bits survive fetch.
        if(installs!=(TEST==2 ? 511 : n)) $fatal(1,"cache install handshake count=%0d",installs);
        if(dut.user_mode) $fatal(1,"automatic return did not clear user mode");
        if($size(dut.integrated6.ram)!=3072 || $size(dut.integrated2.rom)!=8192 ||
            $size(dut.integrated2.preempt_cache.words)!=512)
            $fatal(1,"wrong physical storage depth");
        $display("PASS PREEMPT core TEST=%0d HALF_NS=%0d QUANTUM=%0d SLOT=%0d timers=%0d syscalls=%0d faults=%0d DIV=%0d stacklow=%0d",
            TEST,HALF_NS,QUANTUM,SLOT,timers,syscalls,faults,divs,expected_stack_low);
        $finish;
    end
    initial begin #30000000; $fatal(1,"preempt watchdog TEST=%0d PC=%0d state=%0d timers=%0d",TEST,pc,
        dut.software_extensions.extensions.state,timers); end
endmodule
