`timescale 1ns/1ps
module preempt_os_wrapper_tb;
    reg clock=0, reset_n=0, sck=0, mosi=0, cs_n=1;
    always #10 clock=~clock;
    wire miso;
    wire [3:0] dig;
    wire [7:0] seg;
    wire led;
    reg [63:0] received;
    integer i;
    PreemptOS #(.CPU_HALF_PERIOD(25), .ROM_MIF("")) dut(
        .CLOCK_50(clock), .RESET_N(reset_n), .SPI_SCK(sck), .SPI_MOSI(mosi),
        .SPI_CS_N(cs_n), .SPI_MISO(miso), .LED(led), .DIG(dig), .SEG(seg));
    function [7:0] crc(input [55:0] body);
        reg [7:0] value;
        integer bitno;
        begin
            value=0;
            for(bitno=55;bitno>=0;bitno=bitno-1)
                value=value[7]^body[bitno] ? (value<<1)^8'h07 : value<<1;
            crc=value;
        end
    endfunction
    function [63:0] frame(input valid,ack,seq,input [31:0] word_value);
        reg [55:0] body;
        begin
            body={8'ha5,8'h5a,5'd0,seq,ack,valid,word_value[7:0],word_value[15:8],
                word_value[23:16],word_value[31:24]};
            frame={body,crc(body)};
        end
    endfunction
    task transfer(input [63:0] value);
        integer bitno;
        reg bit_value;
        begin
            #7 cs_n=0;
            #1;
            if(miso!==1'b1) $fatal(1,"physical MISO first bit not preloaded");
            #200;
            for(bitno=63;bitno>=0;bitno=bitno-1) begin
                mosi=value[bitno]; #4000;
                bit_value=miso; received[bitno]=miso; sck=1;
                #2000;
                if(miso!==bit_value) $fatal(1,"mode0 MISO changed at sample edge");
                #2000 sck=0;
            end
            #4000 cs_n=1;
            #1;
            if(miso!==1'bz) $fatal(1,"physical MISO not released on CS");
            #1000;
            if(received[63:48]!==16'ha55a || crc(received[63:8])!==received[7:0])
                $fatal(1,"invalid physical64-bit frame=%h",received);
        end
    endtask
    initial begin
        for(i=0;i<8192;i=i+1) dut.core.integrated2.rom[i]=32'h0e000000;
        dut.core.integrated2.rom[0]=32'h08208000; // RX r1
        dut.core.integrated2.rom[1]=32'h028103ff; // MOVi r2,-1
        dut.core.integrated2.rom[2]=32'h01118440; // SUBs r3,r1,r2
        dut.core.integrated2.rom[3]=32'h1e0003fd; // BEQi -3
        dut.core.integrated2.rom[4]=32'h08320400; // TX r4,r1
        #100;
        if(dut.core.pc!==0 || dut.core.current_flags!==0 || miso!==1'bz)
            $fatal(1,"preempt wrapper cold reset/release");
        reset_n=1;
        transfer(frame(1,0,1,32'h89abcdef));
        wait(dut.bridge.tx_pending);
        transfer(frame(0,0,1,0));
        if(received!==frame(1,1,1,32'h89abcdef))
            $fatal(1,"physical wrapper raw word mismatch got=%h",received);
        transfer(frame(0,1,1,0));
        if(dut.bridge.tx_pending) $fatal(1,"physical ACK not consumed");
        reset_n=0; #100;
        if(dut.core.pc!==0 || dut.core.current_flags!==0 || dut.core.user_mode!==0 ||
            dut.core.software_extensions.extensions.armed!==0 ||
            dut.core.mapped_base!==0 || dut.bridge.rx_valid!==0 || dut.bridge.tx_pending!==0)
            $fatal(1,"warm reset leaked execution state");
        for(i=0;i<32;i=i+1)
            if(dut.core.integrated3.regBank[i]!==0) $fatal(1,"warm reset r%0d",i);
        $display("PASS PREEMPT physical wrapper:original core,64-bit SPI raw word/CRC/ACK/tri-state,cold/warm reset");
        $finish;
    end
    initial begin #3000000; $fatal(1,"preempt wrapper watchdog PC=%0d",dut.core.pc); end
endmodule
