// Mode 0, MSB-first PHY in the 50 MHz clock domain. Byte zero occupies
// frame[7:0]. Allow at least four clock cycles per SPI half period.
module microos_spi(
    input clock, input reset,
    input spi_sck, input spi_mosi, input spi_cs_n,
    output reg spi_miso, output spi_miso_oe,
    input [511:0] tx_frame, input tx_has_reply,
    output reg transaction_start, output reg transaction_done,
    output reg transaction_good, output reg transaction_reply,
    output reg rx_valid, output reg [7:0] rx_byte
);
    // Quartus synchronizer identification is assigned explicitly in MicroOS.qsf.
    reg [1:0] sck_sync, mosi_sync, cs_sync;
    reg sck_previous, cs_previous;
    reg [9:0] bit_count;
    reg [7:0] rx_shift;
    reg [511:0] tx_latched;
    integer byte_number;
    wire sck_rise = sck_sync[1] && !sck_previous;
    wire sck_fall = !sck_sync[1] && sck_previous;

    // The wrapper uses this enable for its tri-state driver. Release is
    // immediate on physical CS, independent of synchronizer latency.
    assign spi_miso_oe = !spi_cs_n;

    always @(posedge clock) begin
        if (reset) begin
            sck_sync <= 0; mosi_sync <= 0; cs_sync <= 2'b11;
            sck_previous <= 0; cs_previous <= 1;
            bit_count <= 0; rx_shift <= 0; tx_latched <= 0;
            spi_miso <= 0; rx_valid <= 0; rx_byte <= 0;
            transaction_start <= 0; transaction_done <= 0;
            transaction_good <= 0; transaction_reply <= 0;
        end else begin
            sck_sync <= {sck_sync[0], spi_sck};
            mosi_sync <= {mosi_sync[0], spi_mosi};
            cs_sync <= {cs_sync[0], spi_cs_n};
            sck_previous <= sck_sync[1];
            cs_previous <= cs_sync[1];
            rx_valid <= 0;
            transaction_start <= 0;
            transaction_done <= 0;
            if (cs_previous && !cs_sync[1]) begin
                transaction_start <= 1;
                transaction_good <= 0;
                transaction_reply <= tx_has_reply;
                bit_count <= 0;
                rx_shift <= 0;
                // Static byte reversal puts the next serial bit at the MSB,
                // avoiding a 512-to-1 indexed mux on every falling edge.
                for (byte_number = 0; byte_number < 64; byte_number = byte_number + 1)
                    tx_latched[511-byte_number*8 -: 8] <= tx_frame[byte_number*8 +: 8];
                spi_miso <= tx_frame[7];
            end else if (!cs_previous && cs_sync[1]) begin
                transaction_done <= 1;
                transaction_good <= bit_count == 10'd512;
                spi_miso <= 0;
            end else if (!cs_sync[1]) begin
                if (sck_rise) begin
                    // Saturate above the bound so extra clocks never wrap.
                    if (bit_count < 10'd513) bit_count <= bit_count + 1'b1;
                    if (bit_count < 10'd512) begin
                        rx_shift <= {rx_shift[6:0], mosi_sync[1]};
                        if (bit_count[2:0] == 7) begin
                            rx_byte <= {rx_shift[6:0], mosi_sync[1]};
                            rx_valid <= 1;
                        end
                    end
                end
                if (sck_fall) begin
                    tx_latched <= {tx_latched[510:0], 1'b0};
                    spi_miso <= tx_latched[510];
                end
            end
        end
    end
endmodule
