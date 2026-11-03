`timescale 1ns/1ps
module microos_wrapper_tb;
    reg clock=0, reset_n=0, cs_n=1;
    wire miso, led;
    wire [3:0] digits;
    wire [7:0] segments;
    always #10 clock=~clock;
    MicroOS #(.VIRTUAL_SPI(0), .LENGTH0(0), .LENGTH1(0), .LENGTH2(0), .LENGTH3(0)) dut(
        .CLOCK_50(clock), .RESET_N(reset_n), .KEY(4'b1111),
        .SPI_SCK(1'b0), .SPI_MOSI(1'b0), .SPI_CS_N(cs_n),
        .SPI_MISO(miso), .LED(led), .DIG(digits), .SEG(segments)
    );
    initial begin
        #101;
        if(miso !== 1'bz) $fatal(1,"MISO driven during deselected reset");
        reset_n=1;
        #1000;
        if(miso !== 1'bz) $fatal(1,"MISO driven with CS high");
        if(led !== 1'b1 || segments !== 8'hc0) $fatal(1,"Reset indicators not deterministic");
        cs_n=0;
        #101;
        if(miso !== 1'b1) $fatal(1,"Selected MISO did not prepare A5 MSB");
        cs_n=1;
        #1;
        if(miso !== 1'bz) $fatal(1,"MISO release waited for a clock edge");
        $display("PASS: microOS physical-mode wrapper tristate and reset (simulation only)");
        $finish;
    end
    initial begin #10000; $fatal(1,"Wrapper watchdog"); end
endmodule
