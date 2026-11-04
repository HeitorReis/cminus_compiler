// Quartus Prime Verilog Template
// Simple Dual Port RAM with separate read/write addresses and
// separate read/write clocks

module DataMemory
#(parameter DATA_WIDTH=64, parameter ADDR_WIDTH=6,
  parameter SOFTWARE_OS=0, parameter MIF_FILE="", parameter HEX_FILE="",
  parameter RAM_WORDS=2**ADDR_WIDTH)
(
	input [(DATA_WIDTH-1):0] new_data,
	input [(ADDR_WIDTH-1):0] mem_addr, write_addr,
	input we, clock, fast_clock,
	output reg [(DATA_WIDTH-1):0] ram_output,
	input reset,
	input context_active,
	input context_write,
	input [(ADDR_WIDTH-1):0] context_addr,
	input [(DATA_WIDTH-1):0] context_data
);
	
	// Declare the RAM variable
	(* ram_init_file = MIF_FILE *)
	reg [DATA_WIDTH-1:0] ram [RAM_WORDS-1:0];
	initial begin
		if (HEX_FILE != "") $readmemh(HEX_FILE, ram);
	end

	generate if (SOFTWARE_OS) begin : software_memory
		reg previous_clock;
		always @(posedge fast_clock) begin
			if (reset) previous_clock <= 0;
			else begin
				previous_clock <= clock;
				if (context_active) begin
					if (context_write) ram[context_addr] <= context_data;
				end else if (clock && !previous_clock && we)
					ram[write_addr] <= new_data;
			end
			ram_output <= ram[context_active ? context_addr : mem_addr];
		end
	end else begin : legacy_memory
	
	always @ (posedge clock) begin // Write in positive edge
		
		// If Store -> WRITE
		if (we) begin
			ram[write_addr] <= new_data;
		end 
		
	end
	
	always @ (posedge fast_clock) begin
		ram_output <= ram[mem_addr];
	end
	end endgenerate
	
endmodule
