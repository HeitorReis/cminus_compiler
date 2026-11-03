`timescale 1ns/1ps
`include "software_shell_config.vh"

// Raw text/block peripheral only. All commands execute from C-minus ROM.
module software_os_shell_tb;
    reg fast_clock=0, clock=0, reset=1;
    always #10 fast_clock=~fast_clock;
    always #400 clock=~clock;
    wire rx_valid, rx_ready, tx_valid;
    wire [31:0] rx_data, tx_data, pc;
    reg [31:0] replies[0:16383];
    reg [7:0] disk[0:447], expected_disk[0:447];
    reg [7:0] lines[0:`SHELL_LINES*64-1];
    reg [7:0] expected_text[0:`SHELL_TEXT_SIZE-1];
    reg [7:0] payload[0:63];
    reg [31:0] header=0, pending_line=0, argument=0;
    integer head=0, tail=0, operation=0, position=0;
    integer count0=0, count1=0, line_index=0, text_index=0, i;
    integer writes=0, reads=0;
    assign rx_valid=head<tail;
    assign rx_data=replies[head];

    integrated #(.SOFTWARE_OS(1), .ROM_ADDR_WIDTH(13),
        .ROM_MIF(""), .DATA_MIF(""), .ROM_HEX(`SHELL_ROM), .DATA_HEX(`SHELL_RAM)) dut(
        .clock(clock), .fast_clock(fast_clock), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0),
        .write_condition(), .output0(), .output1(), .output2(), .output3(), .pc(pc),
        .test0(), .test1(), .test2(), .test3(),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(1'b1));

    task respond;
        input [31:0] request_header;
        begin
            if(tail>16290) $fatal(1,"reply buffer exhausted");
            replies[tail]=32'hd0000000 | (request_header & 32'h00ffffff); tail=tail+1;
            replies[tail]=0; tail=tail+1;
        end
    endtask

    always @(posedge fast_clock) if(!reset) begin
        if(rx_ready && rx_valid) head<=head+1;
        if(tx_valid) begin
            if(position==0) begin
                if(tx_data[31:24]!==8'hc0) $fatal(1,"bad request header");
                header=tx_data; operation=tx_data[23:16];
                if(operation==6) pending_line=header;
                else if(operation==8) begin
                    respond(header); replies[tail]=2; tail=tail+1;
                end else if(operation==2 || operation==3 || operation==4 || operation==7 || operation==9) position=1;
                else $fatal(1,"unexpected opcode%0d",operation);
            end else if(position==1) begin
                argument=tx_data;
                if(operation==2) begin
                    if(header[15:8]==0) begin
                        if(tx_data!==count0+1) $fatal(1,"PID0 context lost");
                        count0=count0+1;
                    end else if(header[15:8]==1) begin
                        if(tx_data!==count1+101) $fatal(1,"PID1 context lost");
                        count1=count1+1;
                    end else $fatal(1,"unexpected numeric shell output");
                    respond(header); position=0;
                end else if(operation==3) begin
                    if(argument>6) $fatal(1,"bad read block");
                    respond(header);
                    for(i=0;i<64;i=i+1) begin
                        replies[tail]={24'd0,disk[argument*64+i]}; tail=tail+1;
                    end
                    reads=reads+1; position=0;
                end else position=2;
            end else begin
                if(tx_data>255) $fatal(1,"payload is not a byte");
                payload[position-2]=tx_data[7:0];
                if((operation==7 || operation==9) && position==33) begin
                    if(argument>32) $fatal(1,"bad text length");
                    for(i=0;i<argument;i=i+1) begin
                        if(text_index>=`SHELL_TEXT_SIZE) $fatal(1,"extra text");
                        if(payload[i]!==expected_text[text_index])
                            $fatal(1,"text mismatch byte%0d actual%0d expected%0d PC%0d",
                                   text_index,payload[i],expected_text[text_index],pc);
                        text_index=text_index+1;
                    end
                    if(operation==9) pending_line=header;
                    else respond(header);
                    position=0;
                end else if(operation==4 && position==65) begin
                    if(argument>6) $fatal(1,"bad write block");
                    for(i=0;i<64;i=i+1) disk[argument*64+i]=payload[i];
                    writes=writes+1; respond(header); position=0;
                end else position=position+1;
            end
        end
        // Deliberately leave first READLINE blocked until both peers finish.
        if(pending_line && count0==4 && count1==4 &&
           dut.integrated6.ram[`SHELL_STATE]==4 &&
           dut.integrated6.ram[`SHELL_STATE+1]==4 &&
           dut.integrated6.ram[`SHELL_STATE+2]==3) begin
            if(line_index>=`SHELL_LINES) $fatal(1,"extra line request");
            respond(pending_line);
            for(i=0;i<64;i=i+1) begin
                replies[tail]={24'd0,lines[line_index*64+i]}; tail=tail+1;
            end
            line_index=line_index+1; pending_line=0;
        end
    end

    initial begin
        for(i=0;i<448;i=i+1) disk[i]=0;
        $readmemh(`SHELL_LINES_FILE, lines);
        $readmemh(`SHELL_TEXT, expected_text);
        $readmemh(`SHELL_DISK, expected_disk);
        #123 reset=0;
        wait(dut.integrated6.ram[`SHELL_STATE+2]==4);
        if(text_index!=`SHELL_TEXT_SIZE || line_index!=`SHELL_LINES)
            $fatal(1,"incomplete console trace");
        for(i=0;i<448;i=i+1)
            if(disk[i]!==expected_disk[i]) $fatal(1,"disk mismatch byte%0d",i);
        $display("PASS C_MINUS_SHELL text=%0d lines=%0d reads=%0d writes=%0d",text_index,line_index,reads,writes);
        $finish;
    end
    initial begin
        #2000000000;
        $fatal(1,"shell timeout PC%0d line%0d text%0d",pc,line_index,text_index);
    end
endmodule
