module InstructionMemory
#(
    parameter DATA_WIDTH = 32,
    parameter ADDR_WIDTH = 13,
    parameter MIF_FILE = "",
    parameter HEX_FILE = ""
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
    localparam PREEMPT_OS = 1;

    (* ram_init_file = MIF_FILE *)
    reg [DATA_WIDTH - 1:0] rom [0:(2**ADDR_WIDTH) - 1];

    initial begin
        if (HEX_FILE != "") $readmemh(HEX_FILE, rom);
    end

    generate if (PREEMPT_OS) begin : preempt_cache
        // INSTALL é privilegiada e preenche toda a imagem antes de executar o usuário.
        reg [31:0] words [0:511];
        reg [DATA_WIDTH-1:0] kernel_instruction;
        reg [31:0] user_instruction;
        reg user_bank, valid_fetch;
        always @(posedge fast_clock) begin
            // Leituras síncronas separadas permitem usar M9K nas duas memórias.
            kernel_instruction <= rom[addr];
            if (cache_write) words[cache_write_addr] <= cache_write_data;
            user_instruction <= words[full_pc[8:0]];
            user_bank <= full_pc>=8192 && full_pc<=8703;
            valid_fetch <= full_pc<=8703;
        end
        // Registra a seleção no clock rápido para reduzir o caminho até a ALU.
        always @(posedge fast_clock) instruction<=!valid_fetch ? 32'd0 :
            (user_bank ? user_instruction : kernel_instruction);
    end endgenerate

endmodule
