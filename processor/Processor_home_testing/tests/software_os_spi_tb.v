`timescale 1ns/1ps

module software_os_spi_tb;
    parameter integer HALF_PERIOD_NS = 4000;
    reg clock = 0, reset = 1;
    always #10 clock = ~clock;
    reg sck = 0, mosi = 0, cs_n = 1;
    wire miso_data, miso_oe;
    tri miso;
    // Stand-in for the external wrapper, not a second driver in the endpoint.
    assign miso = miso_oe ? miso_data : 1'bz;
    reg rx_ready = 0, tx_valid = 0;
    reg [31:0] tx_data = 0;
    wire rx_valid, tx_ready;
    wire [31:0] rx_data;
    software_os_spi dut(
        .clock(clock), .reset(reset), .spi_sck(sck), .spi_mosi(mosi),
        .spi_cs_n(cs_n), .spi_miso(miso_data), .spi_miso_oe(miso_oe),
        .rx_valid(rx_valid), .rx_data(rx_data), .rx_ready(rx_ready),
        .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready)
    );

    reg [63:0] received, bad;
    reg [63:0] golden [0:3];
    integer transfers = 0, delivered = 0, before_count, i;
    reg [31:0] last_delivered = 0, held_data = 0;
    reg stalled = 0;
    always @(posedge clock) begin
        if (!reset) begin
            if (stalled && (!rx_valid || rx_data !== held_data))
                $fatal(1, "RX changed while backpressured");
            if (rx_valid && rx_ready) begin
                delivered = delivered + 1;
                last_delivered = rx_data;
            end
        end
        stalled <= !reset && rx_valid && !rx_ready;
        held_data <= rx_data;
    end

    function [7:0] checksum;
        input [55:0] body;
        reg [7:0] value;
        integer byte_index, bit_index;
        begin
            value = 0;
            for (byte_index = 6; byte_index >= 0; byte_index = byte_index - 1) begin
                value = value ^ body[byte_index*8 +: 8];
                for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1)
                    value = value[7] ? (value << 1) ^ 8'h07 : value << 1;
            end
            checksum = value;
        end
    endfunction

    function [63:0] frame;
        input valid_word, ack, seq;
        input [31:0] word_value;
        reg [55:0] body;
        begin
            body = {8'ha5, 8'h5a, 5'b0, seq, ack, valid_word,
                word_value[7:0], word_value[15:8], word_value[23:16], word_value[31:24]};
            frame = {body, checksum(body)};
        end
    endfunction

    task start_frame;
        begin
            received = 0;
            #7; cs_n = 0;
            #1;
            if (miso_oe !== 1 || miso !== 1)
                $fatal(1, "First MISO bit was not prepared before CS fall");
            #(HALF_PERIOD_NS-1);
        end
    endtask

    task shift_bits;
        input [63:0] value;
        input integer first, count;
        integer bit_index;
        reg sampled;
        begin
            for (bit_index = first; bit_index < first + count; bit_index = bit_index + 1) begin
                mosi = bit_index < 64 ? value[63-bit_index] : 0;
                #(HALF_PERIOD_NS);
                sampled = miso;
                if (sampled !== 0 && sampled !== 1)
                    $fatal(1, "MISO not driven before mode-0 rising edge");
                if (bit_index < 64) received[63-bit_index] = sampled;
                sck = 1;
                #(HALF_PERIOD_NS/2);
                if (miso !== sampled) $fatal(1, "MISO changed on mode-0 sampling edge");
                #(HALF_PERIOD_NS-HALF_PERIOD_NS/2);
                sck = 0;
            end
        end
    endtask

    task finish_frame;
        input drain_at_commit;
        begin
            #(HALF_PERIOD_NS);
            @(negedge clock); cs_n = 1;
            #1;
            if (miso_oe !== 0 || miso !== 1'bz)
                $fatal(1, "MISO did not release immediately on physical CS rise");
            if (drain_at_commit) begin
                // CS crosses two synchronizer flops; consume on the parser edge.
                repeat (2) @(negedge clock);
                rx_ready = 1;
                @(negedge clock); rx_ready = 0;
            end
            #200;
            transfers = transfers + 1;
        end
    endtask

    task transfer;
        input [63:0] value;
        input integer bits;
        begin
            start_frame();
            shift_bits(value, 0, bits);
            finish_frame(0);
        end
    endtask

    task expect_frame;
        input valid_word, ack, seq;
        input [31:0] word_value;
        reg [63:0] expected;
        begin
            expected = frame(valid_word, ack, seq, word_value);
            if (received !== expected)
                $fatal(1, "Frame %0d: got %h expected %h", transfers, received, expected);
        end
    endtask

    task expect_rx;
        input valid_word;
        input [31:0] word_value;
        begin
            if (rx_valid !== valid_word || (valid_word && rx_data !== word_value))
                $fatal(1, "RX mismatch: valid=%b word=%h expected valid=%b word=%h",
                    rx_valid, rx_data, valid_word, word_value);
        end
    endtask

    task enqueue;
        input [31:0] word_value;
        begin
            if (tx_ready !== 1) $fatal(1, "TX unexpectedly full");
            @(negedge clock); tx_data = word_value; tx_valid = 1;
            @(negedge clock); tx_valid = 0;
            #1;
            if (tx_ready !== 0) $fatal(1, "TX did not retain enqueued word");
        end
    endtask

    task consume;
        input [31:0] word_value;
        begin
            expect_rx(1, word_value);
            before_count = delivered;
            @(negedge clock); rx_ready = 1;
            @(negedge clock); rx_ready = 0;
            #1;
            expect_rx(0, 0);
            if (delivered != before_count + 1 || last_delivered !== word_value)
                $fatal(1, "RX handshake did not deliver exactly once");
        end
    endtask

    initial begin
        $readmemh("golden.mem", golden);
        if (frame(0, 0, 0, 0) !== golden[0] ||
            frame(1, 0, 1, 32'h89abcdef) !== golden[1] ||
            frame(1, 1, 1, 32'h89abcdef) !== golden[2] ||
            frame(0, 1, 0, 0) !== golden[3])
            $fatal(1, "Independent Python wire/CRC vectors disagree");
        #101; reset = 0; #200;
        if (miso !== 1'bz || tx_ready !== 1) $fatal(1, "Bad idle/reset state");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 0, 0, 0);
        // Initial sequence zero is already acknowledged, even with VALID set.
        transfer(frame(1, 0, 0, 32'hdeadbeef), 64);
        expect_frame(0, 0, 0, 0); expect_rx(0, 0);

        enqueue(32'h89abcdef);
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(1, 0, 1, 32'h89abcdef);
        if (tx_ready !== 0) $fatal(1, "Initial empty ACK0 consumed first TX sequence1");
        transfer(frame(1, 0, 1, 32'h76543210), 64);
        expect_frame(1, 0, 1, 32'h89abcdef); expect_rx(1, 32'h76543210);
        $display("PASS: duplex words, first sequence1, RX enqueue ACK");

        bad = frame(1, 1, 0, 32'h11112222) ^ 64'h01;
        transfer(bad, 64);
        expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(1, 32'h76543210);
        if (tx_ready !== 0) $fatal(1, "Bad CRC applied ACK");
        for (i = 0; i < 2; i = i + 1) begin
            bad = frame(1, 1, 0, 32'h11112222);
            bad[63-i*8 -: 8] = 0;
            bad[7:0] = checksum(bad[63:8]);
            transfer(bad, 64);
            expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(1, 32'h76543210);
            if (tx_ready !== 0) $fatal(1, "Invalid header applied ACK");
        end
        bad = frame(1, 1, 0, 32'h11112222);
        bad[47] = 1;
        bad[7:0] = checksum(bad[63:8]);
        transfer(bad, 64);
        expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(1, 32'h76543210);
        if (tx_ready !== 0) $fatal(1, "Reserved flag applied ACK");
        transfer(frame(1, 0, 1, 32'hbad0bad0), 64);
        expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(1, 32'h76543210);
        consume(32'h76543210);
        transfer(frame(1, 0, 1, 32'h76543210), 64);
        expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(0, 0);
        // Several lost ACKs retain the same word and sequence indefinitely.
        repeat (3) begin
            transfer(frame(0, 0, 0, 0), 64);
            expect_frame(1, 1, 1, 32'h89abcdef);
            if (tx_ready !== 0) $fatal(1, "Unacknowledged TX disappeared");
        end
        $display("PASS: CRC/header rejection, duplicate suppression, lost ACK retransmission");

        transfer(frame(1, 1, 0, 32'h11112222), 64);
        expect_frame(1, 1, 1, 32'h89abcdef); expect_rx(1, 32'h11112222);
        if (tx_ready !== 1) $fatal(1, "Valid ACK did not retire TX");
        transfer(frame(0, 1, 1, 32'hffffffff), 64);
        expect_frame(0, 0, 1, 0); expect_rx(1, 32'h11112222);
        transfer(frame(1, 0, 1, 32'h33334444), 64);
        expect_frame(0, 0, 1, 0); expect_rx(1, 32'h11112222);
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 0, 1, 0);
        consume(32'h11112222);
        transfer(frame(1, 0, 1, 32'h33334444), 64);
        expect_frame(0, 0, 1, 0); expect_rx(1, 32'h33334444);
        consume(32'h33334444);
        transfer(frame(1, 0, 1, 32'h33334444), 64);
        expect_frame(0, 1, 1, 0); expect_rx(0, 0);
        $display("PASS: RX backpressure withholds ACK until retry enters FIFO");

        enqueue(32'h10203040);
        transfer(frame(0, 1, 0, 0), 64);
        expect_frame(1, 1, 0, 32'h10203040);
        if (tx_ready !== 0) $fatal(1, "Old ACK1 consumed second TX sequence0");
        transfer(frame(0, 0, 0, 0) ^ 64'h80, 64);
        expect_frame(1, 1, 0, 32'h10203040);
        if (tx_ready !== 0) $fatal(1, "Bad CRC retired sequence0");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(1, 1, 0, 32'h10203040);
        if (tx_ready !== 1) $fatal(1, "ACK0 did not retire sequence0");

        // New TX during an empty poll must not inherit that poll's ACK1.
        start_frame();
        shift_bits(frame(0, 1, 0, 0), 0, 24);
        enqueue(32'hcafef00d);
        shift_bits(frame(0, 1, 0, 0), 24, 40);
        finish_frame(0);
        expect_frame(0, 1, 0, 0);
        if (tx_ready !== 0) $fatal(1, "ACK applied to TX absent from CS-fall snapshot");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(1, 1, 1, 32'hcafef00d);
        start_frame();
        shift_bits(frame(0, 0, 0, 0), 0, 16);
        @(negedge clock); tx_valid = 1; tx_data = 32'hbadbad00;
        shift_bits(frame(0, 0, 0, 0), 16, 48);
        @(negedge clock); tx_valid = 0;
        finish_frame(0);
        expect_frame(1, 1, 1, 32'hcafef00d);
        transfer(frame(0, 1, 0, 0), 64);
        expect_frame(1, 1, 1, 32'hcafef00d);
        if (tx_ready !== 1) $fatal(1, "Snapshot TX did not retire");
        $display("PASS: alternating TX sequence, immutable snapshot, pending-only ACK");

        enqueue(32'h55667788);
        for (i = 0; i < 6; i = i + 1) begin
            case (i)
                0: transfer(frame(1, 0, 0, 32'h55556666), 0);
                1: transfer(frame(1, 0, 0, 32'h55556666), 7);
                2: transfer(frame(1, 0, 0, 32'h55556666), 63);
                3: transfer(frame(1, 0, 0, 32'h55556666), 65);
                4: transfer(frame(1, 0, 0, 32'h55556666), 128);
                5: transfer(frame(1, 0, 0, 32'h55556666), 256);
            endcase
            expect_rx(0, 0);
            if (tx_ready !== 0) $fatal(1, "Wrong-length frame applied ACK");
        end
        transfer(frame(0, 1, 0, 0), 64);
        expect_frame(1, 1, 0, 32'h55667788);
        start_frame();
        shift_bits(frame(1, 0, 0, 32'h55556666), 0, 64);
        expect_rx(0, 0);
        if (tx_ready !== 0) $fatal(1, "ACK applied before CS rise");
        finish_frame(0);
        expect_frame(1, 1, 0, 32'h55667788); expect_rx(1, 32'h55556666);
        if (tx_ready !== 1) $fatal(1, "Full-length ACK lost after malformed transfers");
        $display("PASS: strict 64-bit framing, counter saturation, parse only at CS rise");

        before_count = delivered;
        start_frame();
        shift_bits(frame(1, 0, 1, 32'h77778888), 0, 64);
        expect_rx(1, 32'h55556666);
        finish_frame(1);
        expect_frame(0, 0, 0, 0); expect_rx(1, 32'h77778888);
        if (delivered != before_count + 1 || last_delivered !== 32'h55556666)
            $fatal(1, "Simultaneous RX consume/refill lost or duplicated a word");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 1, 0, 0);
        consume(32'h77778888);
        if (delivered != 5) $fatal(1, "Unexpected RX deliveries before reset: %0d", delivered);
        $display("PASS: simultaneous FIFO consume/refill");

        enqueue(32'h99887766);
        transfer(frame(1, 0, 0, 32'h9999aaaa), 64);
        expect_frame(1, 1, 1, 32'h99887766); expect_rx(1, 32'h9999aaaa);
        start_frame();
        shift_bits(frame(1, 1, 1, 32'hbbbbcccc), 0, 21);
        @(negedge clock); reset = 1;
        repeat (4) @(negedge clock);
        cs_n = 1; sck = 0;
        #1;
        if (miso !== 1'bz || miso_oe !== 0) $fatal(1, "Reset transaction failed to release MISO");
        repeat (4) @(negedge clock);
        reset = 0; #200;
        expect_rx(0, 0);
        if (tx_ready !== 1) $fatal(1, "Reset did not empty TX");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 0, 0, 0);
        enqueue(32'hfedcba98);
        transfer(frame(1, 0, 1, 32'h12345678), 64);
        expect_frame(1, 0, 1, 32'hfedcba98); expect_rx(1, 32'h12345678);
        if (tx_ready !== 0) $fatal(1, "ACK0 consumed first post-reset TX");
        transfer(frame(0, 1, 0, 0), 64);
        expect_frame(1, 1, 1, 32'hfedcba98);
        if (tx_ready !== 1) $fatal(1, "Post-reset ACK1 did not retire TX");
        consume(32'h12345678);
        if (delivered != 6) $fatal(1, "Unexpected total RX deliveries: %0d", delivered);
        $display("PASS: reset during active SPI clears FIFOs and sequence state");

        // Also reject malformed traffic with space available in the RX FIFO.
        transfer(frame(1, 1, 0, 32'h01020304) ^ 64'h01, 64);
        expect_frame(0, 1, 1, 0); expect_rx(0, 0);
        for (i = 0; i < 2; i = i + 1) begin
            bad = frame(1, 1, 0, 32'h01020304);
            bad[63-i*8 -: 8] = 0;
            bad[7:0] = checksum(bad[63:8]);
            transfer(bad, 64);
            expect_frame(0, 1, 1, 0); expect_rx(0, 0);
        end
        transfer(frame(0, 1, 0, 0), 64);
        expect_frame(0, 1, 1, 0);

        enqueue(32'h31415926);
        transfer(frame(1, 1, 0, 32'h01020304), 64);
        expect_frame(1, 1, 0, 32'h31415926); expect_rx(1, 32'h01020304);
        if (tx_ready !== 0) $fatal(1, "Mismatched ACK retired TX during RX enqueue");
        transfer(frame(1, 0, 1, 32'h05060708), 64);
        expect_frame(1, 0, 0, 32'h31415926); expect_rx(1, 32'h01020304);
        if (tx_ready !== 1) $fatal(1, "RX backpressure prevented valid TX ACK");
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 0, 0, 0);
        consume(32'h01020304);
        transfer(frame(1, 0, 1, 32'h05060708), 64);
        expect_frame(0, 0, 0, 0); expect_rx(1, 32'h05060708);
        consume(32'h05060708);
        transfer(frame(0, 0, 0, 0), 64);
        expect_frame(0, 1, 0, 0);
        if (delivered != 8) $fatal(1, "Unexpected final RX deliveries: %0d", delivered);
        $display("PASS: malformed RX with FIFO empty, independent TX ACK with RX full");
        $display("PASS: software_os_spi_tb (%0d transactions, %0d deliveries, half-period %0d ns)",
            transfers, delivered, HALF_PERIOD_NS);
        $finish;
    end

    initial begin #100000000; $fatal(1, "software_os_spi_tb watchdog"); end
endmodule
