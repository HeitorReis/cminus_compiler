// One-word FIFOs and alternating-bit stop-and-wait transport, without CPU/OS
// policy. All state uses clock (50 MHz); reset is synchronous and active high.
// SPI: mode 0, MSB first, 125 kHz. Keep CS setup/hold and each SCK half-period
// at least four clock cycles. Byte order: A5 5A flags word[7:0] ... word[31:24]
// CRC8 (poly 07, init 00, no reflection). Flags: {5'b0, own_seq, rx_ack, valid}.
// RX ACK advances on FIFO enqueue, including consume/refill on the same cycle.
module software_os_spi(
    input clock, input reset,
    input spi_sck, input spi_mosi, input spi_cs_n,
    output reg spi_miso, output spi_miso_oe,
    output reg rx_valid, output reg [31:0] rx_data, input rx_ready,
    input tx_valid, input [31:0] tx_data, output tx_ready
);
    reg [1:0] sck_sync, mosi_sync, cs_sync;
    reg sck_previous, cs_previous;
    wire sck_rise = sck_sync[1] && !sck_previous;
    wire sck_fall = !sck_sync[1] && sck_previous;

    reg last_rx_seq, own_seq, tx_pending;
    reg [31:0] tx_word;
    reg [63:0] tx_shift, rx_shift;
    reg [6:0] bit_count;
    reg frame_pending;

    function [7:0] crc8;
        input [55:0] body;
        reg [7:0] value;
        integer i;
        begin
            value = 0;
            for (i = 55; i >= 0; i = i - 1) begin
                if (value[7] ^ body[i]) value = (value << 1) ^ 8'h07;
                else value = value << 1;
            end
            crc8 = value;
        end
    endfunction

    wire [31:0] outgoing_word = tx_pending ? tx_word : 32'd0;
    wire [55:0] outgoing_body = {8'ha5, 8'h5a,
        5'b0, own_seq, last_rx_seq, tx_pending,
        outgoing_word[7:0], outgoing_word[15:8],
        outgoing_word[23:16], outgoing_word[31:24]};
    wire [63:0] prepared_frame = {outgoing_body, crc8(outgoing_body)};
    wire frame_good = bit_count == 7'd64 && rx_shift[63:48] == 16'ha55a &&
        rx_shift[47:43] == 0 &&
        crc8(rx_shift[63:8]) == rx_shift[7:0];

    assign tx_ready = !reset && !tx_pending;
    // The top-level wrapper owns the tri-state driver. Electrical release must
    // follow physical CS immediately, independently of synchronized parsing.
    assign spi_miso_oe = !spi_cs_n;

    always @(posedge clock) begin
        if (reset) begin
            sck_sync <= 0; mosi_sync <= 0; cs_sync <= 2'b11;
            sck_previous <= 0; cs_previous <= 1;
            last_rx_seq <= 0; own_seq <= 0; tx_pending <= 0;
            tx_word <= 0; rx_valid <= 0; rx_data <= 0;
            tx_shift <= 0; rx_shift <= 0; bit_count <= 0;
            frame_pending <= 0;
            // A5 starts with one: preload while idle, before physical CS falls.
            spi_miso <= 1;
        end else begin
            sck_sync <= {sck_sync[0], spi_sck};
            mosi_sync <= {mosi_sync[0], spi_mosi};
            cs_sync <= {cs_sync[0], spi_cs_n};
            sck_previous <= sck_sync[1];
            cs_previous <= cs_sync[1];

            if (rx_valid && rx_ready) rx_valid <= 0;
            if (tx_valid && tx_ready) begin
                tx_word <= tx_data;
                own_seq <= !own_seq;
                tx_pending <= 1;
            end

            if (cs_previous && !cs_sync[1]) begin
                tx_shift <= prepared_frame;
                spi_miso <= prepared_frame[63];
                frame_pending <= tx_pending;
                rx_shift <= 0;
                bit_count <= 0;
            end else if (!cs_previous && cs_sync[1]) begin
                if (frame_good) begin
                    // An ACK only retires the word advertised at this CS fall.
                    // A TX enqueued during an empty poll cannot consume its ACK.
                    if (frame_pending && tx_pending && rx_shift[41] == own_seq)
                        tx_pending <= 0;
                    if (rx_shift[40] && rx_shift[42] != last_rx_seq &&
                        (!rx_valid || rx_ready)) begin
                        rx_data <= {rx_shift[15:8], rx_shift[23:16],
                                    rx_shift[31:24], rx_shift[39:32]};
                        rx_valid <= 1;
                        last_rx_seq <= rx_shift[42];
                    end
                end
                spi_miso <= 1;
            end else if (!cs_sync[1]) begin
                if (sck_rise) begin
                    // Saturate at one extra bit; oversized transfers never wrap.
                    if (bit_count < 7'd65) bit_count <= bit_count + 1'b1;
                    if (bit_count < 7'd64)
                        rx_shift <= {rx_shift[62:0], mosi_sync[1]};
                end
                if (sck_fall) begin
                    tx_shift <= {tx_shift[62:0], 1'b0};
                    spi_miso <= tx_shift[62];
                end
            end else begin
                spi_miso <= 1;
            end
        end
    end
endmodule
