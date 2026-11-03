module MicroOS #(
    parameter ROM_HEX="", DATA_HEX="", parameter VIRTUAL_SPI=1,
    parameter ROM_MIF="../../operating_system/build/rom.mif", DATA_MIF="../../operating_system/build/ram.mif",
    parameter BASE0=0, BASE1=26, BASE2=52, BASE3=71,
    parameter LENGTH0=26, LENGTH1=26, LENGTH2=19, LENGTH3=103
)(
    input CLOCK_50, input RESET_N, input [3:0] KEY,
    input SPI_SCK, SPI_MOSI, SPI_CS_N,
    output SPI_MISO, output LED, output [3:0] DIG, output [7:0] SEG
);
    reg [1:0] reset_sync;
    always @(posedge CLOCK_50 or negedge RESET_N)
        if(!RESET_N) reset_sync<=2'b11;
        else reset_sync<={reset_sync[0],1'b0};
    wire reset=reset_sync[1];
    wire cmd_valid, cmd_ready, rsp_valid, rsp_ready, rsp_error;
    wire [7:0] cmd_opcode, cmd_length, rsp_length;
    wire [383:0] cmd_payload, rsp_payload;
    wire miso_value, miso_oe;
    wire [31:0] console_value;
    wire trace_valid;
    // CS directly controls electrical release; the PHY handles synchronized logic.
    assign SPI_MISO=VIRTUAL_SPI ? miso_value : (!SPI_CS_N && miso_oe) ? miso_value : 1'bz;
    assign LED=~trace_valid;
    microos_frame_bridge bridge(
        .clock(CLOCK_50), .reset(reset), .spi_sck(SPI_SCK), .spi_mosi(SPI_MOSI),
        .spi_cs_n(SPI_CS_N), .spi_miso(miso_value), .spi_miso_oe(miso_oe),
        .cmd_valid(cmd_valid), .cmd_ready(cmd_ready), .cmd_opcode(cmd_opcode),
        .cmd_length(cmd_length), .cmd_payload(cmd_payload), .rsp_valid(rsp_valid),
        .rsp_ready(rsp_ready), .rsp_error(rsp_error), .rsp_length(rsp_length), .rsp_payload(rsp_payload)
    );
    microos_core #(.ROM_HEX(ROM_HEX), .DATA_HEX(DATA_HEX), .ROM_MIF(ROM_MIF), .DATA_MIF(DATA_MIF),
        .BASE0(BASE0), .BASE1(BASE1), .BASE2(BASE2), .BASE3(BASE3),
        .LENGTH0(LENGTH0), .LENGTH1(LENGTH1), .LENGTH2(LENGTH2), .LENGTH3(LENGTH3)) core(
        .clock(CLOCK_50), .reset(reset), .cmd_valid(cmd_valid), .cmd_ready(cmd_ready),
        .cmd_opcode(cmd_opcode), .cmd_length(cmd_length), .cmd_payload(cmd_payload),
        .rsp_valid(rsp_valid), .rsp_ready(rsp_ready), .rsp_error(rsp_error),
        .rsp_length(rsp_length), .rsp_payload(rsp_payload), .console_value(console_value),
        .trace_valid(trace_valid), .trace_pid(), .trace_pc(), .trace_instruction(),
        .trace_reg_we(), .trace_rd(), .trace_reg_data(), .trace_flags(),
        .trace_mem_we(), .trace_mem_addr(), .trace_mem_data(), .trace_task_state()
    );
    microos_hex_display display(CLOCK_50, reset, console_value[15:0], DIG, SEG);
endmodule

module microos_hex_display(input clock, reset, input [15:0] value,
    output reg [3:0] digits, output reg [7:0] segments);
    reg [15:0] counter;
    reg [3:0] nibble;
    always @(posedge clock) if(reset) counter<=0; else counter<=counter+1'b1;
    always @* begin
        digits=~(4'b0001 << counter[15:14]);
        case(counter[15:14])
            0:nibble=value[3:0]; 1:nibble=value[7:4]; 2:nibble=value[11:8]; 3:nibble=value[15:12];
        endcase
        case(nibble)
            0:segments=8'hc0; 1:segments=8'hf9; 2:segments=8'ha4; 3:segments=8'hb0;
            4:segments=8'h99; 5:segments=8'h92; 6:segments=8'h82; 7:segments=8'hf8;
            8:segments=8'h80; 9:segments=8'h90; 10:segments=8'h88; 11:segments=8'h83;
            12:segments=8'hc6; 13:segments=8'ha1; 14:segments=8'h86; 15:segments=8'h8e;
        endcase
    end
endmodule
