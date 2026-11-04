// Quartus Prime Verilog Template
// Single Port ROM

module InstructionMemory
#(
    parameter DATA_WIDTH = 32,
    parameter ADDR_WIDTH = 10,
    parameter MIF_FILE = "modules/program.mif",
    parameter HEX_FILE = "",
    parameter PREEMPT_OS = 0
)
(
    input  [(ADDR_WIDTH - 1):0] addr,
    input                     clock,
    input                     fast_clock,
    output reg [(DATA_WIDTH - 1):0] instruction,
    input [31:0] full_pc,
    input cache_write,
    input [8:0] cache_write_addr,
    input [31:0] cache_write_data
);

    // Caminho relativo à pasta processor/Processor/
    (* ram_init_file = MIF_FILE *)
    reg [DATA_WIDTH - 1:0] rom [0:(2**ADDR_WIDTH) - 1];

    initial begin
        if (HEX_FILE != "") $readmemh(HEX_FILE, rom);
    end

    generate if (PREEMPT_OS) begin : preempt_cache
        // Writable only through the privileged INSTALL mechanism. No reset of
        // the array: the loader installs the complete image before dispatch.
        reg [31:0] words [0:511];
        always @(posedge fast_clock) begin
            if (cache_write) words[cache_write_addr] <= cache_write_data;
            if (full_pc>=8192 && full_pc<=8703)
                instruction <= words[full_pc[8:0]];
            else if (full_pc<8192) instruction <= rom[addr];
            else instruction <= 32'd0; // Full-PC fault handled before commit.
        end
    end else begin : original_rom
        always @(posedge fast_clock) instruction <= rom[addr];
    end endgenerate

endmodule
