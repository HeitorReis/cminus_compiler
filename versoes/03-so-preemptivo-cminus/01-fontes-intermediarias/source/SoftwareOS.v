// Home-only virtual-SPI profile. No physical connector mapping is assumed.
module SoftwareOS #(
    parameter ROM_HEX="", DATA_HEX="",
    parameter ROM_MIF="", DATA_MIF="",
    parameter VIRTUAL_SPI=1,
    parameter ROM_ADDR_WIDTH=12,
    parameter CPU_HALF_PERIOD=2500
)(
    input CLOCK_50, RESET_N,
    input SPI_SCK, SPI_MOSI, SPI_CS_N,
    output SPI_MISO, LED,
    output [3:0] DIG,
    output [7:0] SEG
);
    reg [1:0] reset_sync;
    always @(posedge CLOCK_50 or negedge RESET_N)
        if (!RESET_N) reset_sync<=2'b11;
        else reset_sync<={reset_sync[0],1'b0};
    wire reset=reset_sync[1];

    // Retain the original two CPU phases, with many RAM/read clocks per phase.
    reg [31:0] clock_count;
    reg cpu_clock;
    always @(posedge CLOCK_50) begin
        if (reset) begin clock_count<=0; cpu_clock<=0; end
        else if (clock_count==CPU_HALF_PERIOD-1) begin
            clock_count<=0;
            cpu_clock<=!cpu_clock;
        end else clock_count<=clock_count+1'b1;
    end

    wire rx_valid, rx_ready, tx_valid, tx_ready;
    wire [31:0] rx_data, tx_data, output_value;
    wire miso_value, miso_oe, write_condition;
    assign SPI_MISO=VIRTUAL_SPI ? miso_value : (miso_oe ? miso_value : 1'bz);
    assign LED=~write_condition;

    software_os_spi bridge(
        .clock(CLOCK_50), .reset(reset), .spi_sck(SPI_SCK),
        .spi_mosi(SPI_MOSI), .spi_cs_n(SPI_CS_N),
        .spi_miso(miso_value), .spi_miso_oe(miso_oe),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready)
    );
    integrated #(.SOFTWARE_OS(1), .ROM_ADDR_WIDTH(ROM_ADDR_WIDTH), .RAM_ADDR_WIDTH(11),
        .ROM_MIF(ROM_MIF), .ROM_HEX(ROM_HEX), .DATA_MIF(DATA_MIF), .DATA_HEX(DATA_HEX)) core(
        .clock(cpu_clock), .fast_clock(CLOCK_50), .reset(reset),
        .peripheral_signal(1'b1), .peripheral_value(32'd0),
        .write_condition(write_condition), .output0(), .output1(),
        .output2(output_value), .output3(), .pc(), .test0(), .test1(), .test2(), .test3(),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready)
    );
    software_os_hex_display display(.clock(CLOCK_50), .reset(reset), .number(output_value[15:0]),
        .digits(DIG), .segments(SEG));
endmodule

module software_os_hex_display(input clock, reset, input [15:0] number,
    output reg [3:0] digits, output reg [7:0] segments);
    reg [15:0] refresh_count;
    reg [3:0] nibble;
    always @(posedge clock)
        if (reset) refresh_count<=0;
        else refresh_count<=refresh_count+1'b1;
    always @* begin
        digits=~(4'b0001 << refresh_count[15:14]);
        case (refresh_count[15:14])
            0: nibble=number[3:0];
            1: nibble=number[7:4];
            2: nibble=number[11:8];
            3: nibble=number[15:12];
        endcase
        case (nibble)
            0: segments=8'hc0; 1: segments=8'hf9; 2: segments=8'ha4; 3: segments=8'hb0;
            4: segments=8'h99; 5: segments=8'h92; 6: segments=8'h82; 7: segments=8'hf8;
            8: segments=8'h80; 9: segments=8'h90; 10: segments=8'h88; 11: segments=8'h83;
            12: segments=8'hc6; 13: segments=8'ha1; 14: segments=8'h86; 15: segments=8'h8e;
        endcase
    end
endmodule
