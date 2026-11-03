`timescale 1ns/1ps

// The master samples the actual tri-state net before the rising SCK edge.
module microos_spi_test_master(
    output reg sck = 0, output reg mosi = 0, output reg cs_n = 1,
    input miso, input miso_oe
);
    reg [511:0] received;
    integer half_period = 4000;
    integer byte_gap = 0;
    integer transfers = 0;
    function [15:0] crc16;
        input [415:0] body;
        input integer length;
        reg [15:0] value;
        integer i, j;
        begin
            value = 16'hffff;
            for (i = 0; i < length; i = i + 1) begin
                value = value ^ (body[i*8 +: 8] << 8);
                for (j = 0; j < 8; j = j + 1)
                    if (value[15]) value = (value << 1) ^ 16'h1021;
                    else value = value << 1;
            end
            crc16 = value;
        end
    endfunction
    function [511:0] frame;
        input [7:0] opcode, sequence_number, length;
        input [383:0] payload;
        reg [511:0] value;
        reg [15:0] checksum;
        integer i;
        begin
            value = 0;
            value[47:0] = {length, sequence_number, opcode, 8'd1, 16'h5aa5};
            for (i = 0; i < length; i = i + 1) value[(6+i)*8 +: 8] = payload[i*8 +: 8];
            checksum = crc16(value[431:16], 4 + length);
            value[(6+length)*8 +: 16] = checksum;
            frame = value;
        end
    endfunction
    task transfer;
        input [511:0] value;
        input integer bits;
        integer i, position;
        reg sampled;
        begin
            received = 0;
            #7; cs_n = 0;
            #(half_period);
            if (miso_oe !== 1) $fatal(1, "MISO enable missing with CS low");
            for (i = 0; i < bits; i = i + 1) begin
                position = (i/8)*8 + 7 - i%8;
                mosi = i < 512 ? value[position] : 0;
                #(half_period);
                sampled = miso;
                if (sampled !== 0 && sampled !== 1) $fatal(1, "MISO undriven before rising edge");
                if (i < 512) received[position] = sampled;
                sck = 1;
                #(half_period/2);
                if (miso !== sampled) $fatal(1, "MISO changed on a sampling edge");
                #(half_period-half_period/2);
                sck = 0;
                if (i%8 == 7) #(byte_gap);
            end
            #(half_period); cs_n = 1;
            #1;
            if (miso_oe !== 0 || miso !== 1'bz) $fatal(1, "MISO did not release immediately");
            #4000;
            transfers = transfers + 1;
        end
    endtask
    task expect_frame;
        input [511:0] expected;
        begin
            if (received !== expected)
                $fatal(1, "SPI frame mismatch: got %h expected %h", received, expected);
        end
    endtask
endmodule

module microos_spi_tb;
    reg clock = 0, reset = 1;
    always #10 clock = ~clock;
    wire sck, mosi, cs_n, miso_data, miso_oe;
    tri miso;
    assign miso = miso_oe ? miso_data : 1'bz;
    reg cmd_ready = 1, rsp_valid = 0, rsp_error = 0;
    reg [7:0] rsp_length = 0;
    reg [383:0] rsp_payload = 0;
    wire cmd_valid, rsp_ready;
    wire [7:0] cmd_opcode, cmd_length;
    wire [383:0] cmd_payload;
    microos_frame_bridge dut(clock, reset, sck, mosi, cs_n, miso_data, miso_oe,
        cmd_valid, cmd_ready, cmd_opcode, cmd_length, cmd_payload,
        rsp_valid, rsp_ready, rsp_error, rsp_length, rsp_payload);
    microos_spi_test_master master(sck, mosi, cs_n, miso, miso_oe);
    reg [511:0] golden [0:13];
    reg [511:0] bad;
    integer accepted = 0, starts = 0, writes = 0, responses = 0;
    integer before_count, i;
    reg [7:0] last_opcode, last_length;
    reg [383:0] last_payload;
    reg allow_pending_accept = 0;
    always @(posedge clock) begin
        if (!reset && cmd_valid && cmd_ready) begin
            accepted = accepted + 1;
            if (cmd_opcode == 2) starts = starts + 1;
            if (cmd_opcode == 5) writes = writes + 1;
            last_opcode = cmd_opcode; last_length = cmd_length; last_payload = cmd_payload;
            if (!cs_n && !allow_pending_accept) $fatal(1, "Command applied before CS completed");
        end
        if (!reset && rsp_valid && rsp_ready) responses = responses + 1;
    end
    task respond;
        input error;
        input [7:0] length;
        input [383:0] payload;
        begin
            @(negedge clock);
            rsp_valid = 1; rsp_error = error; rsp_length = length; rsp_payload = payload;
            @(posedge clock);
            while (!rsp_ready) @(posedge clock);
            @(negedge clock); rsp_valid = 0;
            repeat (64) @(negedge clock);
        end
    endtask
    task rejected;
        input [511:0] value;
        input integer bits;
        begin
            before_count = accepted;
            master.transfer(value, bits);
            if (accepted != before_count || cmd_valid) $fatal(1, "Malformed transaction applied a command");
        end
    endtask
    task poll;
        input [511:0] expected;
        begin master.transfer(golden[0], 512); master.expect_frame(expected); end
    endtask

    initial begin
        $readmemh("golden.mem", golden);
        #101; reset = 0;
        #200;
        if (rsp_ready !== 0 || miso !== 1'bz) $fatal(1, "Invalid idle handshake/OE");
        if (master.crc16(72'h393837363534333231, 9) !== 16'h29b1)
            $fatal(1, "CCITT-FALSE golden check failed");
        if (master.frame(2, 8'h31, 1, 1) !== golden[1]) $fatal(1, "Python/RTL request CRC disagree");
        poll(golden[0]);

        bad = golden[1]; bad[0] = !bad[0]; rejected(bad, 512);
        bad = golden[1]; bad[23:16] = 2; rejected(bad, 512);
        bad = golden[1]; bad[47:40] = 49; rejected(bad, 512);
        bad = golden[1]; bad[64] = !bad[64]; rejected(bad, 512);
        bad = golden[1]; bad[511:504] = 1; rejected(bad, 512);
        rejected(golden[1], 40);
        rejected(golden[1] >> 40, 512);
        rejected(golden[1], 96);
        rejected(golden[1], 511);
        rejected(golden[1], 513);
        $display("PASS: CRC/version/length/padding, fragments and bounded CS; no partial apply");

        master.transfer(golden[1], 512);
        if (accepted != 1 || starts != 1 || last_payload != 1) $fatal(1, "START was not accepted exactly once");
        master.expect_frame(golden[0]);
        master.transfer(golden[1], 512);
        if (accepted != 1) $fatal(1, "In-flight retry repeated START");
        poll(golden[0]);
        respond(0, 4, 0);
        bad = golden[0]; bad[48] = !bad[48];
        master.transfer(bad, 512); master.expect_frame(golden[8]);
        master.transfer(master.frame(0, 1, 0, 0), 512); master.expect_frame(golden[8]);
        master.transfer(master.frame(0, 0, 1, 0), 512); master.expect_frame(golden[8]);
        master.transfer(golden[0], 511);
        master.transfer(golden[0], 513); master.expect_frame(golden[8]);
        master.transfer(golden[1], 512); master.expect_frame(golden[8]);
        poll(golden[8]); poll(golden[0]);
        master.transfer(golden[1], 512);
        if (starts != 1) $fatal(1, "Lost ACK retry repeated START");
        poll(golden[8]); poll(golden[0]);
        $display("PASS: later POLL, invalid POLL retention, lost ACK and START dedup");

        master.transfer(golden[3], 512);
        if (starts != 2 || last_payload != 2) $fatal(1, "Same sequence/different payload was deduplicated");
        respond(0, 4, 0); poll(golden[10]);
        master.transfer(golden[2], 512);
        if (writes != 1 || last_length != 8 || last_payload[63:0] != 64'h1234567801000201)
            $fatal(1, "MEM_WRITE byte order/command mismatch");
        respond(0, 4, 0); poll(golden[9]);
        master.transfer(golden[2], 512); poll(golden[9]);
        if (writes != 1) $fatal(1, "Lost ACK retry repeated MEM_WRITE");
        master.transfer(golden[4], 512);
        if (starts != 3) $fatal(1, "Same sequence/different opcode was deduplicated");
        respond(0, 4, 0); poll(golden[11]);
        master.transfer(golden[5], 512); respond(1, 7, 32'hffffffda); poll(golden[12]);
        $display("PASS: full request identity, MEM_WRITE dedup and core errno NACK");

        cmd_ready = 0;
        master.transfer(golden[6], 512);
        if (!cmd_valid || cmd_opcode != 1 || cmd_length != 0 || rsp_ready)
            $fatal(1, "Command backpressure handshake mismatch");
        before_count = accepted;
        master.transfer(golden[2], 512);
        if (!cmd_valid || cmd_opcode != 1 || accepted != before_count)
            $fatal(1, "Queue pressure changed outstanding command");
        rsp_valid = 1; rsp_error = 0; rsp_length = 4; rsp_payload = 32'h76543210;
        poll(golden[0]);
        if (rsp_ready || !cmd_valid) $fatal(1, "Response accepted before command handshake");
        @(negedge clock); cmd_ready = 1;
        repeat (70) @(negedge clock);
        if (rsp_ready || cmd_valid || accepted != before_count + 1)
            $fatal(1, "Response backpressure/command acceptance failed");
        // Keep valid asserted with different data: queued reply cannot be replaced.
        rsp_payload = 32'hdeadbeef;
        poll(master.frame(8'h81, 8'h44, 4, 32'h76543210));
        rsp_valid = 0;
        poll(golden[0]);
        $display("PASS: stable cmd_valid under backpressure, depth-one queue and rsp_ready");

        master.transfer(golden[7], 512);
        if (cmd_payload !== golden[7][431:48] || last_length != 48)
            $fatal(1, "Maximum-length payload mismatch");
        allow_pending_accept = 1;
        fork
            begin master.transfer(golden[0], 512); master.expect_frame(golden[0]); end
            begin #30000; respond(0, 48, golden[7][431:48]); end
        join
        allow_pending_accept = 0;
        poll(golden[13]);
        poll(golden[0]);
        // Fastest supported sampling and gaps at byte boundaries within one CS.
        master.half_period = 80;
        master.byte_gap = 1000;
        master.transfer(golden[7], 512);
        if (last_opcode != 8'h55) $fatal(1, "Minimum half-period command failed");
        poll(golden[13]);
        master.half_period = 4000;
        master.byte_gap = 0;
        $display("PASS: 48-byte payload, response snapshot during POLL and four-clock half period");

        master.transfer(golden[6], 512); respond(0, 49, 0);
        poll(master.frame(8'hff, 8'h44, 4, 32'hffffffea));
        before_count = accepted;
        @(negedge clock); reset = 1;
        repeat (4) @(negedge clock);
        reset = 0; #200;
        master.transfer(golden[1], 512);
        if (accepted != before_count + 1) $fatal(1, "Reset did not clear dedup cache");
        $display("PASS: malformed core response bounded and reset clears cache");
        $display("PASS: microos_spi_tb (%0d transactions, %0d commands, %0d responses)",
            master.transfers, accepted, responses);
        $finish;
    end
    initial begin #500000000; $fatal(1, "SPI test watchdog"); end
endmodule

// Uses the four actual program images and manifest parameters supplied by the
// runner. Diagnostics, mutations, execution and dedup all cross the SPI pins.
module microos_spi_core_tb;
    parameter BASE0=0, BASE1=1024, BASE2=2048, BASE3=3072;
    parameter LENGTH0=1024, LENGTH1=1024, LENGTH2=1024, LENGTH3=1024;
    reg clock = 0, reset = 1;
    always #10 clock = ~clock;
    wire sck, mosi, cs_n, miso_data, miso_oe;
    tri miso;
    assign miso = miso_oe ? miso_data : 1'bz;
    wire cmd_valid, cmd_ready, rsp_valid, rsp_ready, rsp_error;
    wire [7:0] cmd_opcode, cmd_length, rsp_length;
    wire [383:0] cmd_payload, rsp_payload;
    microos_frame_bridge bridge(clock, reset, sck, mosi, cs_n, miso_data, miso_oe,
        cmd_valid, cmd_ready, cmd_opcode, cmd_length, cmd_payload,
        rsp_valid, rsp_ready, rsp_error, rsp_length, rsp_payload);
    microos_core #(.ROM_HEX("core_rom.hex"), .DATA_HEX("core_ram.hex"),
        .BASE0(BASE0), .BASE1(BASE1), .BASE2(BASE2), .BASE3(BASE3),
        .LENGTH0(LENGTH0), .LENGTH1(LENGTH1), .LENGTH2(LENGTH2), .LENGTH3(LENGTH3))
        core(.clock(clock), .reset(reset), .cmd_valid(cmd_valid), .cmd_ready(cmd_ready),
            .cmd_opcode(cmd_opcode), .cmd_length(cmd_length), .cmd_payload(cmd_payload),
            .rsp_valid(rsp_valid), .rsp_ready(rsp_ready), .rsp_error(rsp_error),
            .rsp_length(rsp_length), .rsp_payload(rsp_payload), .console_value(),
            .trace_valid(), .trace_pid(), .trace_pc(), .trace_instruction(),
            .trace_reg_we(), .trace_rd(), .trace_reg_data(), .trace_flags(),
            .trace_mem_we(), .trace_mem_addr(), .trace_mem_data(), .trace_task_state());
    microos_spi_test_master master(sck, mosi, cs_n, miso, miso_oe);
    integer accepted = 0, starts = 0, writes = 0, i;
    reg [511:0] request, saved, corrupt;
    reg [7:0] sequence_number;
    always @(posedge clock) if (!reset && cmd_valid && cmd_ready) begin
        accepted = accepted + 1;
        if (cmd_opcode == 2) starts = starts + 1;
        if (cmd_opcode == 5) writes = writes + 1;
    end
    task exchange;
        input [7:0] opcode, sequence_number, length;
        input [383:0] payload;
        begin
            master.transfer(master.frame(opcode, sequence_number, length, payload), 512);
            #50000;
            master.transfer(master.frame(0, 0, 0, 0), 512);
            if (master.received[31:24] !== (opcode | 8'h80) ||
                master.received[39:32] !== sequence_number)
                $fatal(1, "Real core SPI opcode/sequence mismatch");
            master.expect_frame(master.frame(opcode | 8'h80, sequence_number,
                master.received[47:40], master.received[431:48]));
        end
    endtask
    initial begin
        #101; reset = 0; #50000;
        exchange(1, 1, 0, 0);
        if (master.received[47:40] != 36) $fatal(1, "Real core STATUS size");
        for (i = 0; i < 4; i = i + 1)
            if (master.received[(6+i*9)*8 +: 8] != 0) $fatal(1, "Boot task not UNUSED");

        request = master.frame(5, 2, 8, 64'h1234567801000201);
        corrupt = request; corrupt[112] = !corrupt[112];
        master.transfer(corrupt, 512);
        if (writes != 0) $fatal(1, "Bad CRC mutated actual core");
        exchange(4, 3, 4, 32'h01000201);
        if (master.received[79:48] != 0) $fatal(1, "Rejected write changed actual RAM");
        master.transfer(request, 512); #50000;
        master.transfer(master.frame(0, 0, 0, 0), 512);
        saved = master.received;
        master.expect_frame(master.frame(8'h85, 2, 4, 0));
        master.transfer(request, 512);
        master.transfer(master.frame(0, 0, 0, 0), 512); master.expect_frame(saved);
        if (writes != 1) $fatal(1, "Real core MEM_WRITE retry repeated mutation");
        exchange(4, 4, 4, 32'h01000201);
        if (master.received[79:48] != 32'h12345678) $fatal(1, "Real core RAM wire endian mismatch");

        for (i = 0; i < 4; i = i + 1) begin
            sequence_number = 8'h20 + i;
            request = master.frame(2, sequence_number, 1, i);
            master.transfer(request, 512); #50000;
            master.transfer(master.frame(0, 0, 0, 0), 512);
            saved = master.received;
            master.expect_frame(master.frame(8'h82, sequence_number, 4, 0));
            master.transfer(request, 512);
            master.transfer(master.frame(0, 0, 0, 0), 512); master.expect_frame(saved);
            if (starts != i + 1) $fatal(1, "Actual program restarted on lost ACK retry");
        end
        exchange(1, 8'h40, 0, 0);
        for (i = 0; i < 4; i = i + 1)
            if (master.received[(6+i*9)*8 +: 8] == 0)
                $fatal(1, "Actual installed program did not start");
        master.transfer(master.frame(8'h7e, 8'h41, 0, 0), 512); #50000;
        master.transfer(master.frame(0, 0, 0, 0), 512);
        master.expect_frame(master.frame(8'hff, 8'h41, 4, 32'hffffffea));
        $display("PASS: microos_spi_core_tb (four actual programs, STATUS/MEM_READ/MEM_WRITE/START/NACK, dedup)");
        $finish;
    end
    initial begin #500000000; $fatal(1, "Core SPI test watchdog"); end
endmodule

// Deterministic external provider for the compiled demos. All observations and
// completions cross SPI; the retained file words are not a filesystem model.
module microos_spi_e2e_tb;
    parameter BASE0=0, BASE1=1024, BASE2=2048, BASE3=3072;
    parameter LENGTH0=1024, LENGTH1=1024, LENGTH2=1024, LENGTH3=1024;
    reg clock = 0, reset = 1;
    always #10 clock = ~clock;
    wire sck, mosi, cs_n, miso_data, miso_oe;
    tri miso;
    assign miso = miso_oe ? miso_data : 1'bz;
    wire cmd_valid, cmd_ready, rsp_valid, rsp_ready, rsp_error;
    wire [7:0] cmd_opcode, cmd_length, rsp_length;
    wire [383:0] cmd_payload, rsp_payload;
    microos_frame_bridge bridge(clock, reset, sck, mosi, cs_n, miso_data, miso_oe,
        cmd_valid, cmd_ready, cmd_opcode, cmd_length, cmd_payload,
        rsp_valid, rsp_ready, rsp_error, rsp_length, rsp_payload);
    microos_core #(.ROM_HEX("core_rom.hex"), .DATA_HEX("core_ram.hex"),
        .BASE0(BASE0), .BASE1(BASE1), .BASE2(BASE2), .BASE3(BASE3),
        .LENGTH0(LENGTH0), .LENGTH1(LENGTH1), .LENGTH2(LENGTH2), .LENGTH3(LENGTH3))
        core(.clock(clock), .reset(reset), .cmd_valid(cmd_valid), .cmd_ready(cmd_ready),
            .cmd_opcode(cmd_opcode), .cmd_length(cmd_length), .cmd_payload(cmd_payload),
            .rsp_valid(rsp_valid), .rsp_ready(rsp_ready), .rsp_error(rsp_error),
            .rsp_length(rsp_length), .rsp_payload(rsp_payload), .console_value(),
            .trace_valid(), .trace_pid(), .trace_pc(), .trace_instruction(),
            .trace_reg_we(), .trace_rd(), .trace_reg_data(), .trace_flags(),
            .trace_mem_we(), .trace_mem_addr(), .trace_mem_data(), .trace_task_state());
    microos_spi_test_master master(sck, mosi, cs_n, miso, miso_oe);

    integer accepted = 0, completions = 0, memory_writes = 0;
    integer completed_events = 0, duplicate_replies = 0, rejected_completions = 0;
    integer states [0:3], output_count [0:3];
    integer i, iteration, file_stage = 0, file_mode = -1;
    reg [7:0] sequence_number = 1, input_token;
    reg [511:0] last_request, last_response;
    reg [319:0] memory_words;
    reg [95:0] file_words = 0;
    reg file_open = 0, input_seen = 0, input_released = 0, peers_finished_blocked = 0;
    reg [15:0] write_address, read_address;
    reg [7:0] event_pid, event_token;
    reg [15:0] event_service;
    reg [31:0] event_a, event_b, event_c;
    reg [383:0] payload;

    always @(posedge clock) if (!reset && cmd_valid && cmd_ready) begin
        accepted = accepted + 1;
        if (cmd_opcode == 6) completions = completions + 1;
        if (cmd_opcode == 5) memory_writes = memory_writes + 1;
    end

    task receive_reply;
        input [7:0] opcode, seq, length;
        integer attempts;
        reg found;
        begin
            found = 0;
            for (attempts = 0; attempts < 16 && !found; attempts = attempts + 1) begin
                master.transfer(master.frame(0, 0, 0, 0), 512);
                if (master.received[31:24] == 0) begin
                    master.expect_frame(master.frame(0, 0, 0, 0));
                end else begin
                    if (master.received[31:24] !== opcode || master.received[39:32] !== seq ||
                        (length != 8'hff && master.received[47:40] !== length) ||
                        (length == 8'hff && master.received[47:40] != 0 && master.received[47:40] != 16))
                        $fatal(1, "E2E response header: opcode %h seq %h length %0d, expected %h/%h/%0d",
                            master.received[31:24], master.received[39:32], master.received[47:40],
                            opcode, seq, length);
                    master.expect_frame(master.frame(opcode, seq, master.received[47:40], master.received[431:48]));
                    found = 1;
                end
            end
            if (!found) $fatal(1, "E2E response exceeded bounded POLLs");
        end
    endtask

    task exchange;
        input [7:0] opcode, length, response_length;
        input [383:0] data;
        input error;
        reg [7:0] seq;
        begin
            seq = sequence_number;
            sequence_number = sequence_number + 1'b1;
            last_request = master.frame(opcode, seq, length, data);
            master.transfer(last_request, 512);
            receive_reply(error ? 8'hff : opcode | 8'h80, seq, response_length);
            last_response = master.received;
        end
    endtask

    task duplicate_last;
        integer before_count;
        begin
            before_count = accepted;
            master.transfer(last_request, 512);
            receive_reply(last_response[31:24], last_response[39:32], last_response[47:40]);
            master.expect_frame(last_response);
            if (accepted != before_count) $fatal(1, "E2E retry repeated a core command");
            duplicate_replies = duplicate_replies + 1;
        end
    endtask

    task memory_read;
        input [7:0] p;
        input [15:0] address;
        input [7:0] count;
        reg [383:0] data;
        begin
            data = 0;
            data[31:0] = {count, address, p};
            exchange(4, 4, count * 4, data, 0);
            memory_words = master.received[367:48];
        end
    endtask

    task status;
        integer p;
        begin
            exchange(1, 0, 36, 0, 0);
            for (p = 0; p < 4; p = p + 1) begin
                states[p] = master.received[(6+p*9)*8 +: 8];
                if (states[p] < 1 || states[p] > 4)
                    $fatal(1, "E2E invalid active task state PID %0d: %0d", p, states[p]);
                if (states[p] == 4 && master.received[(11+p*9)*8 +: 32] !== 0)
                    $fatal(1, "E2E task fault PID %0d: %h", p, master.received[(11+p*9)*8 +: 32]);
            end
        end
    endtask

    task complete;
        input [7:0] p, tok;
        input [31:0] value;
        reg [383:0] data;
        begin
            data = 0;
            data[47:0] = {value, tok, p};
            exchange(6, 6, 4, data, 0);
            if (master.received[79:48] !== 0) $fatal(1, "E2E COMPLETE acknowledgement");
            completed_events = completed_events + 1;
            duplicate_last();
            // A new sequence carrying the old token must fail, including when
            // the task has already blocked on its next service or terminated.
            exchange(6, 6, 4, data, 1);
            if (master.received[79:48] !== 32'hffffffea)
                $fatal(1, "E2E stale COMPLETE did not return EINVAL");
            rejected_completions = rejected_completions + 1;
        end
    endtask

    task file_service;
        reg [383:0] data;
        begin
            if (event_pid != 3) $fatal(1, "E2E unexpected file caller PID %0d", event_pid);
            case (event_service)
                5: begin
                    if (file_open || (file_stage != 0 && file_stage != 3) ||
                        event_b != (file_stage == 0 ? 1 : 0))
                        $fatal(1, "E2E OPEN ordering/mode mismatch");
                    memory_read(3, event_a[15:0], 5);
                    if (event_a >= 224 || memory_words[159:0] !==
                        160'h000000000000006f0000006d0000006500000064)
                        $fatal(1, "E2E OPEN filename is not demo");
                    file_open = 1; file_mode = event_b; file_stage = file_stage + 1;
                    complete(event_pid, event_token, 2);
                end
                7: begin
                    if (file_stage != 1 || !file_open || file_mode != 1 || event_a != 2 || event_c != 3)
                        $fatal(1, "E2E WRITE fd/count/order mismatch");
                    if (event_b + 3 > 224) $fatal(1, "E2E WRITE buffer outside partition");
                    write_address = event_b[15:0];
                    memory_read(3, write_address, 3);
                    if (memory_words[95:0] !== 96'h0000000a0000004200000041)
                        $fatal(1, "E2E MEM_READ did not deliver AB newline");
                    file_words = memory_words[95:0]; file_stage = file_stage + 1;
                    complete(event_pid, event_token, 3);
                end
                6: begin
                    if (file_stage != 4 || !file_open || file_mode != 0 || event_a != 2 || event_c != 3)
                        $fatal(1, "E2E READ fd/count/order mismatch");
                    if (event_b + 3 > 224) $fatal(1, "E2E READ buffer outside partition");
                    read_address = event_b[15:0];
                    memory_read(3, read_address, 3);
                    if (memory_words[95:0] !== 0) $fatal(1, "E2E read buffer not initially zero");
                    data = 0;
                    data[31:0] = {8'd3, read_address, 8'd3};
                    data[127:32] = file_words;
                    exchange(5, 16, 4, data, 0);
                    if (master.received[79:48] !== 0) $fatal(1, "E2E MEM_WRITE acknowledgement");
                    duplicate_last();
                    if (memory_writes != 1) $fatal(1, "E2E MEM_WRITE retry applied twice");
                    memory_read(3, read_address, 3);
                    if (memory_words[95:0] !== file_words) $fatal(1, "E2E MEM_WRITE/readback mismatch");
                    file_stage = file_stage + 1;
                    complete(event_pid, event_token, 3);
                end
                8: begin
                    if (!file_open || (file_stage != 2 && file_stage != 5) || event_a != 2)
                        $fatal(1, "E2E CLOSE fd/order mismatch");
                    file_open = 0; file_stage = file_stage + 1;
                    complete(event_pid, event_token, 0);
                end
                default: $fatal(1, "E2E unexpected file service %0d", event_service);
            endcase
        end
    endtask

    initial begin
        master.half_period = 80; // Four CLOCK_50 cycles per half period.
        for (i = 0; i < 4; i = i + 1) begin states[i] = 0; output_count[i] = 0; end
        #101; reset = 0; #50000;
        for (i = 0; i < 4; i = i + 1) begin
            exchange(2, 1, 4, i, 0);
            if (master.received[79:48] !== 0) $fatal(1, "E2E START failed PID %0d", i);
        end

        for (iteration = 0; iteration < 128; iteration = iteration + 1) begin
            status();
            if (!input_released && states[0] == 4 && states[1] == 4 && states[3] == 4) begin
                if (!input_seen || states[2] != 3 || output_count[2] != 0 || file_stage != 6)
                    $fatal(1, "E2E peers did not finish while input PID 2 remained BLOCKED");
                peers_finished_blocked = 1;
                complete(2, input_token, 32'hffffffef);
                input_released = 1;
                $display("PASS: SPI E2E peers TERMINATED while PID 2 BLOCKED; completing input with -17");
            end
            if (states[0] == 4 && states[1] == 4 && states[2] == 4 && states[3] == 4) begin
                if (!peers_finished_blocked || !input_released || file_open || file_stage != 6 ||
                    output_count[0] != 4 || output_count[1] != 4 || output_count[2] != 2 ||
                    output_count[3] != 2 || completed_events != 19)
                    $fatal(1, "E2E incomplete outputs/services at termination");
                memory_read(3, write_address, 3);
                if (memory_words[95:0] !== file_words) $fatal(1, "E2E final source RAM mismatch");
                memory_read(3, read_address, 3);
                if (memory_words[95:0] !== file_words || file_words !== 96'h0000000a0000004200000041)
                    $fatal(1, "E2E final destination RAM mismatch");
                $display("PASS: SPI E2E outputs PID0=[1,2,3,4] PID1=[101,102,103,104] PID2=[-17,2] PID3=[3,3]");
                $display("PASS: SPI E2E file fd2 OPEN/WRITE/CLOSE/OPEN/READ/CLOSE; AB newline RAM bidirectional");
                $display("PASS: microos_spi_e2e_tb (%0d transactions, %0d commands, 4 demos TERMINATED, %0d completions, %0d cached retries, %0d rejected tokens; deterministic bench provider)",
                    master.transfers, accepted, completed_events, duplicate_replies, rejected_completions);
                $finish;
            end

            // EVENT size is 0 or 16; ff selects this bounded variable response.
            exchange(7, 0, 8'hff, 0, 0);
            if (master.received[47:40] == 16) begin
                event_pid = master.received[55:48]; event_token = master.received[63:56];
                event_service = master.received[79:64]; event_a = master.received[111:80];
                event_b = master.received[143:112]; event_c = master.received[175:144];
                if (event_pid >= 4) $fatal(1, "E2E invalid EVENT PID");
                duplicate_last();
                case (event_service)
                    3: begin
                        if (event_pid != 2 || input_released) $fatal(1, "E2E unexpected input service");
                        if (!input_seen) begin
                            input_seen = 1; input_token = event_token;
                            payload = 0; payload[47:0] = {32'hffffffef, event_token ^ 8'h80, 8'd2};
                            exchange(6, 6, 4, payload, 1);
                            if (master.received[79:48] !== 32'hffffffea)
                                $fatal(1, "E2E wrong-token COMPLETE did not return EINVAL");
                            rejected_completions = rejected_completions + 1;
                            status();
                            if (states[2] != 3) $fatal(1, "E2E wrong token resumed input task");
                        end else if (input_token != event_token) $fatal(1, "E2E input event changed while blocked");
                    end
                    4: begin
                        case (event_pid)
                            0: if (output_count[0] >= 4 || event_a != output_count[0] + 1)
                                $fatal(1, "E2E counter1 output mismatch");
                            1: if (output_count[1] >= 4 || event_a != output_count[1] + 101)
                                $fatal(1, "E2E counter2 output mismatch");
                            2: if (!input_released || output_count[2] >= 2 ||
                                event_a !== (output_count[2] == 0 ? 32'hffffffef : 32'd2))
                                $fatal(1, "E2E inputworker output mismatch");
                            3: if (output_count[3] >= 2 || event_a != 3 ||
                                file_stage != (output_count[3] == 0 ? 2 : 5))
                                $fatal(1, "E2E filedemo output mismatch");
                        endcase
                        output_count[event_pid] = output_count[event_pid] + 1;
                        complete(event_pid, event_token, 0);
                    end
                    5, 6, 7, 8: file_service();
                    default: $fatal(1, "E2E unexpected service %0d", event_service);
                endcase
            end
        end
        $fatal(1, "E2E demo/event instruction budget exhausted");
    end
    initial begin #500000000; $fatal(1, "SPI E2E watchdog"); end
endmodule
