// Single outstanding command and persistent last-request/reply cache.
// Payload byte zero occupies [7:0]; all integers on the wire are little-endian.
// reset is synchronous, active high. All core handshakes use clock.
module microos_frame_bridge(
    input clock, input reset,
    input spi_sck, input spi_mosi, input spi_cs_n,
    output spi_miso, output spi_miso_oe,
    output reg cmd_valid, input cmd_ready,
    output [7:0] cmd_opcode, output [7:0] cmd_length,
    output [383:0] cmd_payload,
    input rsp_valid, output rsp_ready, input rsp_error,
    input [7:0] rsp_length, input [383:0] rsp_payload
);
    localparam [511:0] EMPTY_POLL = {448'd0, 64'hf274000000015aa5};
    wire transaction_start, transaction_done, transaction_good, transaction_reply;
    wire rx_valid;
    wire [7:0] rx_byte;
    reg reply_pending, in_flight, cache_valid, cache_reply_valid;
    reg [7:0] cache_opcode, cache_sequence, cache_length;
    reg [383:0] cache_payload;
    reg [447:0] reply_frame;
    assign cmd_opcode = cache_opcode;
    assign cmd_length = cache_length;
    assign cmd_payload = cache_payload;

    microos_spi phy(
        .clock(clock), .reset(reset), .spi_sck(spi_sck), .spi_mosi(spi_mosi),
        .spi_cs_n(spi_cs_n), .spi_miso(spi_miso), .spi_miso_oe(spi_miso_oe),
        .tx_frame(reply_pending ? {64'd0, reply_frame} : EMPTY_POLL),
        .tx_has_reply(reply_pending), .transaction_start(transaction_start),
        .transaction_done(transaction_done), .transaction_good(transaction_good),
        .transaction_reply(transaction_reply), .rx_valid(rx_valid), .rx_byte(rx_byte)
    );

    function [15:0] crc_byte;
        input [15:0] previous;
        input [7:0] value;
        reg [15:0] crc;
        integer bit_number;
        begin
            crc = previous ^ {value, 8'd0};
            for (bit_number = 0; bit_number < 8; bit_number = bit_number + 1)
                crc = crc[15] ? (crc << 1) ^ 16'h1021 : crc << 1;
            crc_byte = crc;
        end
    endfunction

    reg [6:0] rx_index;
    reg frame_good, crc_match;
    reg [15:0] rx_crc;
    reg [7:0] crc_low, request_opcode, request_sequence, request_length;
    reg [383:0] request_payload;
    wire duplicate = cache_valid && request_opcode == cache_opcode &&
        request_sequence == cache_sequence && request_length == cache_length &&
        request_payload == cache_payload;

    reg building;
    reg [6:0] build_index;
    reg [7:0] build_opcode, build_length;
    reg build_bad_length;
    reg [15:0] build_crc;
    reg [7:0] build_byte;
    integer byte_number;
    always @* begin
        build_byte = 0;
        case (build_index)
            0: build_byte = 8'ha5;
            1: build_byte = 8'h5a;
            2: build_byte = 1;
            3: build_byte = build_opcode;
            4: build_byte = cache_sequence;
            5: build_byte = build_length;
            default: begin
                if (build_index < 6 + build_length) begin
                    if (build_bad_length)
                        build_byte = build_index == 6 ? 8'hea : 8'hff;
                    else build_byte = rsp_payload[(build_index-6)*8 +: 8];
                end
                else if (build_index == 6 + build_length) build_byte = build_crc[7:0];
                else if (build_index == 7 + build_length) build_byte = build_crc[15:8];
            end
        endcase
    end

    // Build while valid is held by the producer; acknowledge only at publish.
    // This removes a payload snapshot without relying on post-handshake data.
    assign rsp_ready = !reset && building && build_index == 8 + build_length;

    always @(posedge clock) begin
        if (reset) begin
            cmd_valid <= 0;
            reply_pending <= 0; in_flight <= 0; cache_valid <= 0;
            cache_reply_valid <= 0; cache_opcode <= 0; cache_sequence <= 0;
            cache_length <= 0; cache_payload <= 0; reply_frame <= EMPTY_POLL[447:0];
            rx_index <= 0; frame_good <= 0; crc_match <= 0; rx_crc <= 16'hffff;
            crc_low <= 0; request_opcode <= 0; request_sequence <= 0;
            request_length <= 0; request_payload <= 0;
            building <= 0; build_index <= 0; build_opcode <= 0;
            build_length <= 0; build_bad_length <= 0;
            build_crc <= 16'hffff;
        end else begin
            if (cmd_valid && cmd_ready) cmd_valid <= 0;
            if (transaction_start) begin
                rx_index <= 0; frame_good <= 1; crc_match <= 0;
                rx_crc <= 16'hffff; request_payload <= 0;
                request_opcode <= 0; request_sequence <= 0; request_length <= 0;
            end
            if (rx_valid) begin
                rx_index <= rx_index + 1'b1;
                case (rx_index)
                    0: if (rx_byte != 8'ha5) frame_good <= 0;
                    1: if (rx_byte != 8'h5a) frame_good <= 0;
                    2: if (rx_byte != 1) frame_good <= 0;
                    3: request_opcode <= rx_byte;
                    4: request_sequence <= rx_byte;
                    5: begin
                        request_length <= rx_byte;
                        if (rx_byte > 48) frame_good <= 0;
                    end
                    default: begin
                        if (request_length <= 48) begin
                            if (rx_index < 6 + request_length) begin
                                // Constant slices infer byte enables rather than
                                // a variable-position 384-bit write network.
                                for (byte_number = 0; byte_number < 48; byte_number = byte_number + 1)
                                    if (rx_index == 6 + byte_number)
                                        request_payload[byte_number*8 +: 8] <= rx_byte;
                            end
                            else if (rx_index == 6 + request_length) crc_low <= rx_byte;
                            else if (rx_index == 7 + request_length)
                                crc_match <= {rx_byte, crc_low} == rx_crc;
                            else if (rx_byte != 0) frame_good <= 0;
                        end
                    end
                endcase
                if (rx_index >= 2 && rx_index < 6 + request_length)
                    rx_crc <= crc_byte(rx_crc, rx_byte);
            end

            if (transaction_done && transaction_good && rx_index == 64 &&
                frame_good && crc_match) begin
                if (request_opcode == 0) begin
                    if (request_sequence == 0 && request_length == 0 && transaction_reply)
                        reply_pending <= 0;
                end else if (duplicate) begin
                    // Retries during execution wait; completed retries replay
                    // the exact cached response even after its POLL was lost.
                    if (cache_reply_valid) reply_pending <= 1;
                end else if (!in_flight && !reply_pending && !building) begin
                    cache_valid <= 1; cache_reply_valid <= 0;
                    cache_opcode <= request_opcode; cache_sequence <= request_sequence;
                    cache_length <= request_length; cache_payload <= request_payload;
                    cmd_valid <= 1; in_flight <= 1;
                end
                // Queue pressure leaves the request retryable without changing
                // the pending command, reply or deduplication cache.
            end

            if (rsp_valid && in_flight && !cmd_valid && !building && !reply_pending) begin
                building <= 1; build_index <= 0; reply_frame <= 0;
                build_crc <= 16'hffff;
                build_bad_length <= !rsp_error && rsp_length > 48;
                if (rsp_error || rsp_length > 48) begin
                    build_opcode <= 8'hff; build_length <= 4;
                end else begin
                    build_opcode <= cache_opcode | 8'h80;
                    build_length <= rsp_length;
                end
            end
            if (building) begin
                if (build_index == 8 + build_length) begin
                    reply_pending <= 1;
                    cache_reply_valid <= 1; in_flight <= 0; building <= 0;
                end else begin
                    for (byte_number = 0; byte_number < 56; byte_number = byte_number + 1)
                        if (build_index == byte_number)
                            reply_frame[byte_number*8 +: 8] <= build_byte;
                    if (build_index >= 2 && build_index < 6 + build_length)
                        build_crc <= crc_byte(build_crc, build_byte);
                    build_index <= build_index + 1'b1;
                end
            end
        end
    end
endmodule
