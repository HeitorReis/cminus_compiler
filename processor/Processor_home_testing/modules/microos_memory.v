module microos_memory #(
    parameter ROM_HEX = "", parameter DATA_HEX = "",
    parameter ROM_MIF = "../../operating_system/build/rom.mif",
    parameter DATA_MIF = "../../operating_system/build/ram.mif"
)(
    input clock,
    input [11:0] rom_addr, output reg [31:0] instruction,
    input [9:0] init_addr, output reg [31:0] init_data,
    input [9:0] ram_addr, input ram_we, input [31:0] ram_wdata,
    output reg [31:0] ram_rdata
);
    (* ram_init_file = ROM_MIF *) reg [31:0] rom [0:4095];
    (* ram_init_file = DATA_MIF *) reg [31:0] data_init [0:1023];
    reg [31:0] ram [0:1023];
    // Simulation images contain one hexadecimal word per line. Synthesis uses MIF.
    // synthesis translate_off
    integer image_file;
    initial begin
        if (ROM_HEX != "") begin
            image_file=$fopen(ROM_HEX,"r");
            if(!image_file) $fatal(1,"ROM_HEX image not found: %s",ROM_HEX);
            $fclose(image_file); $readmemh(ROM_HEX, rom);
        end
        if (DATA_HEX != "") begin
            image_file=$fopen(DATA_HEX,"r");
            if(!image_file) $fatal(1,"DATA_HEX image not found: %s",DATA_HEX);
            $fclose(image_file); $readmemh(DATA_HEX, data_init);
        end
    end
    // synthesis translate_on
    always @(posedge clock) begin
        instruction <= rom[rom_addr];
        init_data <= data_init[init_addr];
        ram_rdata <= ram[ram_addr];
        if (ram_we) ram[ram_addr] <= ram_wdata;
    end
endmodule

module microos_registers(
    input clock, input [6:0] addr, input we,
    input [31:0] wdata, output reg [31:0] rdata
);
    reg [31:0] bank [0:127];
    always @(posedge clock) begin
        rdata <= bank[addr];
        if (we) bank[addr] <= wdata;
    end
endmodule
