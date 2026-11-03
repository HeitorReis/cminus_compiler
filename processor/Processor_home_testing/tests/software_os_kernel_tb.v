`timescale 1ns/1ps
`include "software_kernel_config.vh"

// The peripheral is raw blocks and terminal words only. All OS decisions run
// as compiled C-minus instructions inside the original integrated datapath.
module software_os_kernel_tb;
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    always #400 clock=~clock;
    wire rx_valid, rx_ready, tx_valid;
    wire [31:0] rx_data, tx_data, pc;
    reg [31:0] replies[0:8191];
    integer head=0, tail=0;
    reg [7:0] disk[0:447];
    reg [31:0] request_header, pending_input, argument;
    integer operation=0, position=0, block_number=0;
    integer count0=0, count1=0, count2=0, boot=0, stage=0, transfers=0;
    integer read_count=0, write_count=0, i;
    integer expected0=1, expected1=101;

    assign rx_valid=head<tail;
    assign rx_data=replies[head];
    integrated #(.SOFTWARE_OS(1), .ROM_MIF(""), .DATA_MIF(""),
        .ROM_HEX(`KERNEL_ROM), .DATA_HEX(`KERNEL_RAM)) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0),
        .write_condition(), .output0(), .output1(), .output2(), .output3(), .pc(pc),
        .test0(), .test1(), .test2(), .test3(),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(1'b1)
    );

    task respond;
        input [31:0] header;
        input [31:0] status;
        begin
            if (tail>8100) $fatal(1,"bench reply queue exhausted");
            replies[tail]=32'hd0000000 | (header & 32'h00ffffff); tail=tail+1;
            replies[tail]=status; tail=tail+1;
        end
    endtask

    task console_output;
        input integer pid;
        input [31:0] value;
        begin
            if(pid==0) begin
                if(value!==expected0) $fatal(1,"task0 context lost: %d",value);
                expected0=expected0+1; count0=count0+1;
            end else if(pid==1) begin
                if(value!==expected1) $fatal(1,"task1 context lost: %d",value);
                expected1=expected1+1; count1=count1+1;
            end else if(pid==2) begin
                if(boot==0) begin
                    case(count2)
                        0,1: if(value!==0) $fatal(1,"first mount/read failed %h",value);
                        2: if(value!==1) $fatal(1,"first write failed %h",value);
                        3: if(value!==700) $fatal(1,"menu missing");
                        default: $fatal(1,"unexpected task2 output");
                    endcase
                end else begin
                    case(count2)
                        0: if(value!==0) $fatal(1,"remount failed");
                        1: if(value!==1) $fatal(1,"persisted length wrong");
                        2: if(value!==65) $fatal(1,"persisted byte lost");
                        3: if(value!==1) $fatal(1,"second write failed");
                        4: if(value!==700) $fatal(1,"second menu missing");
                        default: $fatal(1,"unexpected second task2 output");
                    endcase
                end
                count2=count2+1;
            end else $fatal(1,"invalid PID");
            $display("OUTPUT boot=%0d pid=%0d value=%0d",boot,pid,$signed(value));
        end
    endtask

    always @(posedge fast_clock) if(!reset) begin
        if(rx_ready && rx_valid) head<=head+1;
        if(tx_valid) begin
            if(position==0) begin
                if(tx_data[31:24]!==8'hc0) $fatal(1,"request header invalid %h",tx_data);
                request_header=tx_data;
                operation=tx_data[23:16];
                if(operation==1) begin pending_input=tx_data; position=0; end
                else if(operation==2 || operation==3 || operation==4) position=1;
                else $fatal(1,"unexpected operation %0d",operation);
            end else if(position==1) begin
                argument=tx_data;
                if(operation==2) begin
                    console_output(request_header[15:8],tx_data);
                    respond(request_header,0); position=0;
                end else begin
                    block_number=tx_data;
                    if(block_number<0 || block_number>6) $fatal(1,"bad block");
                    if(operation==3) begin
                        respond(request_header,0);
                        for(i=0;i<64;i=i+1) begin
                            replies[tail]={24'd0,disk[block_number*64+i]}; tail=tail+1;
                        end
                        read_count=read_count+1; position=0;
                    end else position=2;
                end
            end else begin
                if(tx_data>255) $fatal(1,"nonbyte block payload");
                disk[block_number*64+position-2]=tx_data[7:0];
                if(position==65) begin
                    respond(request_header,0); write_count=write_count+1; position=0;
                end else position=position+1;
            end
        end
        // Do not satisfy INPUT until both other tasks have progressed to exit.
        if(pending_input && count0==4 && count1==4 &&
           dut.integrated6.ram[`KERNEL_STATE]==4 && dut.integrated6.ram[`KERNEL_STATE+1]==4 &&
           dut.integrated6.ram[`KERNEL_STATE+2]==3) begin
            if(stage==0) begin
                if(dut.integrated6.ram[`KERNEL_STATE+2]!==3) $fatal(1,"INPUT was not task-blocking");
                respond(pending_input,0); replies[tail]=boot==0 ? 65 : 66; tail=tail+1;
                pending_input=0; stage=1;
            end else if(stage==1 && count2==(boot==0 ? 4 : 5)) begin
                respond(pending_input,0); replies[tail]=0; tail=tail+1;
                pending_input=0; stage=2;
            end
        end
    end

    always @(posedge clock) if(!reset && !dut.os_busy &&
        dut.current_instr_code[27:20]==8'h81) transfers=transfers+1;

    initial begin
        pending_input=0;
        for(i=0;i<448;i=i+1) disk[i]=0;
        #123 reset=0;
        wait(stage==2 && dut.integrated6.ram[`KERNEL_STATE+2]==4);
        if(disk[64]!==65 || transfers<10) $fatal(1,"first boot failed");
        @(negedge fast_clock); reset=1;
        boot=1; stage=0; count0=0; count1=0; count2=0;
        expected0=1; expected1=101; head=0; tail=0; pending_input=0; position=0;
        #2000 reset=0;
        wait(stage==2 && dut.integrated6.ram[`KERNEL_STATE+2]==4);
        if(disk[64]!==66 || read_count<4 || write_count<4) $fatal(1,"second boot failed");
        $display("PASS C_MINUS_KERNEL original_datapath transfers=%0d reads=%0d writes=%0d",transfers,read_count,write_count);
        $finish;
    end
    initial begin
        #400000000;
        $fatal(1,"kernel bench timeout PC=%0d stage=%0d counts=%0d/%0d/%0d",pc,stage,count0,count1,count2);
    end
endmodule
