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
        reg [DATA_WIDTH-1:0] kernel_instruction;
        reg [31:0] user_instruction;
        reg user_bank, valid_fetch;
        always @(posedge fast_clock) begin
            // Separate synchronous read templates are necessary for Quartus
            // to infer BOTH arrays as M9K, rather than expanding the ROM mux.
            kernel_instruction <= rom[addr];
            if (cache_write) words[cache_write_addr] <= cache_write_data;
            user_instruction <= words[full_pc[8:0]];
            user_bank <= full_pc>=8192 && full_pc<=8703;
            valid_fetch <= full_pc<=8703;
        end
        // Pipeline the selected instruction in CLOCK_50. The CPU leaves
        // several fast edges before commit; this removes M9K read/mux delay
        // from the ALU critical path. Defaults preserve the original ROM.
        always @(posedge fast_clock) instruction<=!valid_fetch ? 32'd0 :
            (user_bank ? user_instruction : kernel_instruction);
    end else begin : original_rom
        always @(posedge fast_clock) instruction <= rom[addr];
    end endgenerate

endmodule
