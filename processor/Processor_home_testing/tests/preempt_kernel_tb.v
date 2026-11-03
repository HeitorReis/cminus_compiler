`timescale 1ns/1ps
`include "preempt_kernel_config.vh"
module preempt_kernel_tb;
    reg fast_clock=0,clock=0,reset=1;
    always #10 fast_clock=~fast_clock;
    always #100 clock=~clock;
    wire rx_valid,rx_ready,tx_valid;
    wire [31:0] rx_data,tx_data,pc;
    reg [31:0] replies[0:131071],catalog[0:`TEST_CATALOG_COUNT*608-1],expected_out[0:186];
    reg [7:0] lines[0:`TEST_LINES_N*64-1],guards[0:`TEST_LINES_N-1];
    reg [7:0] expected_text[0:`TEST_TEXT_N-1],payload[0:63],disk[0:447];
    integer head=0,tail=0,position=0,op=0,arg=0,program_id=0,offset=0;
    integer text_index=0,line_index=0,i,j,ready,checks=0;
    integer outputs[0:10];
    reg [31:0] header,pending_line=0;
    assign rx_valid=head<tail;
    assign rx_data=replies[head];
    integrated #(.SOFTWARE_OS(1),.PREEMPT_OS(1),.PREEMPT_QUANTUM(1000),
        .ROM_ADDR_WIDTH(13),.RAM_ADDR_WIDTH(12),.RAM_WORDS(3072),
        .ROM_MIF(""),.DATA_MIF(""),.ROM_HEX(`TEST_ROM),.DATA_HEX(`TEST_RAM)) dut(
        .clock(clock),.fast_clock(fast_clock),.reset(reset),
        .peripheral_signal(1'b1),.peripheral_value(32'd0),
        .write_condition(),.output0(),.output1(),.output2(),.output3(),.pc(pc),
        .test0(),.test1(),.test2(),.test3(),.rx_valid(rx_valid),.rx_data(rx_data),
        .rx_ready(rx_ready),.tx_valid(tx_valid),.tx_data(tx_data),.tx_ready(1'b1));
    task respond;
        input [31:0] h;
        begin
            if(tail>131000)$fatal(1,"reply buffer full");
            replies[tail]=32'hd0000000|(h&32'h00ffffff);tail=tail+1;
            replies[tail]=0;tail=tail+1;
        end
    endtask
    always @(posedge fast_clock)if(!reset)begin
        if(rx_ready&&rx_valid)head<=head+1;
        if(tx_valid)begin
            if(position==0)begin
                if(tx_data[31:24]!==8'hc0)$fatal(1,"header");
                header=tx_data;op=tx_data[23:16];
                if(op==8)begin respond(header);replies[tail]=3;tail=tail+1;end
                else if(op==6)pending_line=header;
                else if(op==5)begin for(i=0;i<448;i=i+1)disk[i]=0;respond(header);end
                else position=1;
            end else if(position==1)begin
                arg=tx_data;
                if(op==2)begin
                    j=header[15:8];
                    if(j>10||outputs[j]>=expected_out[j*17])$fatal(1,"extra output PID%0d",j);
                    if(tx_data!==expected_out[j*17+1+outputs[j]])$fatal(1,"PID%0d output mismatch",j);
                    outputs[j]=outputs[j]+1;respond(header);position=0;
                end else if(op>=10&&op<=12)begin
                    if(op==11)begin program_id=arg;offset=576;end
                    else if(op==10)begin program_id=arg/512;offset=arg%512;end
                    else begin program_id=arg/64;offset=512+arg%64;end
                    if(program_id>=`TEST_CATALOG_COUNT||offset>576)$fatal(1,"catalog bounds");
                    respond(header);
                    for(i=0;i<32;i=i+1)begin
                        replies[tail]=catalog[program_id*608+offset+i];tail=tail+1;
                    end
                    position=0;
                end else if(op==3)begin
                    if(arg>6)$fatal(1,"disk bounds");
                    respond(header);
                    for(i=0;i<64;i=i+1)begin replies[tail]={24'd0,disk[arg*64+i]};tail=tail+1;end
                    position=0;
                end else if(op==4||op==7||op==9)position=2;
                else $fatal(1,"unexpected op%0d",op);
            end else begin
                if(tx_data>255)$fatal(1,"byte payload");
                payload[position-2]=tx_data;
                if((op==7||op==9)&&position==33)begin
                    if(arg>32)$fatal(1,"text length");
                    for(i=0;i<arg;i=i+1)begin
                        if(text_index>=`TEST_TEXT_N)$fatal(1,"extra text");
                        if(payload[i]!==expected_text[text_index])
                            $fatal(1,"text mismatch index%0d actual%0d expected%0d PC%0d",text_index,payload[i],expected_text[text_index],pc);
                        text_index=text_index+1;
                    end
                    if(op==9)pending_line=header;
                    else respond(header);
                    position=0;
                end else if(op==4&&position==65)begin
                    for(i=0;i<64;i=i+1)disk[arg*64+i]=payload[i];
                    respond(header);position=0;
                end else position=position+1;
            end
        end
        if(pending_line&&line_index<`TEST_LINES_N&&dut.integrated6.ram[`TEST_STATE]==3)begin
            ready=1;
            if(guards[line_index]==11)begin
                for(j=1;j<11;j=j+1)if(dut.integrated6.ram[`TEST_STATE+j]!=4)ready=0;
            end else if(guards[line_index]!=0)begin
                if(dut.integrated6.ram[`TEST_SYSCALL+guards[line_index]]!=1)ready=0;
            end
            if(ready)begin
                respond(pending_line);
                for(i=0;i<64;i=i+1)begin replies[tail]={24'd0,lines[line_index*64+i]};tail=tail+1;end
                line_index=line_index+1;pending_line=0;
            end
        end
        if(pending_line&&line_index==`TEST_LINES_N&&text_index==`TEST_TEXT_N)begin
            for(j=1;j<11;j=j+1)begin
                if(outputs[j]!=expected_out[j*17])$fatal(1,"missing PID%0d outputs",j);
                if(dut.integrated6.ram[`TEST_STATE+j]!=4)$fatal(1,"PID%0d unfinished",j);
                if(dut.integrated6.ram[`TEST_EXITCODE+j]!=0)$fatal(1,"PID%0d failed",j);
            end
            $display("PASS PREEMPT C_MINUS_KERNEL text%0d lines%0d",text_index,line_index);
            $finish;
        end
    end
    initial begin
        for(i=0;i<448;i=i+1)disk[i]=0;
        for(i=0;i<11;i=i+1)outputs[i]=0;
        $readmemh(`TEST_CATALOG,catalog);$readmemh(`TEST_LINES,lines);
        $readmemh(`TEST_GUARDS,guards);$readmemh(`TEST_TEXT,expected_text);$readmemh(`TEST_OUTPUTS,expected_out);
        #123 reset=0;
    end
    initial begin
        #(64'd8000000000);
        $fatal(1,"preempt kernel timeout PC%0d line%0d text%0d",pc,line_index,text_index);
    end
endmodule
