// Opt-in preemptive mechanisms on the ORIGINAL integrated datapath.
// Scheduler, PID choice, syscalls and program loading are C-minus software.
// Physical P1 SPI: same 64-bit frame PHY as SoftwareOS_EP4CE10.
module PreemptOS #(
    parameter ROM_HEX="", DATA_HEX="",
    parameter ROM_MIF="", DATA_MIF="",
    parameter PREEMPT_QUANTUM=1000,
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
    assign SPI_MISO=miso_oe ? miso_value : 1'bz;
    assign LED=~write_condition;

    software_os_spi bridge(
        .clock(CLOCK_50), .reset(reset), .spi_sck(SPI_SCK),
        .spi_mosi(SPI_MOSI), .spi_cs_n(SPI_CS_N),
        .spi_miso(miso_value), .spi_miso_oe(miso_oe),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready)
    );
    integrated #(.SOFTWARE_OS(1), .PREEMPT_OS(1), .PREEMPT_QUANTUM(PREEMPT_QUANTUM),
        .ROM_ADDR_WIDTH(13), .RAM_ADDR_WIDTH(12), .RAM_WORDS(3072),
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
