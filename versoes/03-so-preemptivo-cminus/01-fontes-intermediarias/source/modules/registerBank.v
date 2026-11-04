module registerBank #(parameter SOFTWARE_OS=0) (

	// Addresses
	input [4:0] RhAddress,
	input [4:0] RoAddress,
	input [4:0] RdAddress,
	
	// Values
	input [31:0] WriteData,
	input [31:0] new_LinkValue,
	
	// Codes
	input store_link_signal,
	input store_reg_signal,
	
	// Clock
	input clock, fast_clock,
	
	input reset,
	
	// Outputs
	output reg [31:0] RhValue,
	output reg [31:0] RoValue,
	output reg [31:0] RdValue,
	output reg [31:0] LinkValue,
	
	// Test
	output reg [31:0] r4_value,
	output reg [31:0] r31_value,
	input context_read,
	input [4:0] context_read_addr,
	output [31:0] context_read_data,
	output [31:0] context_link,
	input context_write,
	input [4:0] context_write_addr,
	input [31:0] context_write_data,
	input context_link_write,
	input [31:0] context_link_data
);

	reg [31:0] regBank [31:0]; // Register bank
	reg [31:0] LinkRegister;
	wire [4:0] rh_read_address=(SOFTWARE_OS && context_read) ? context_read_addr : RhAddress;
	wire [31:0] rh_read_value=regBank[rh_read_address];
	

	generate if (SOFTWARE_OS) begin : software_writes
		reg previous_clock;
		wire write_register=context_write || (clock && !previous_clock && store_reg_signal);
		wire [4:0] write_address=context_write ? context_write_addr : RdAddress;
		wire [31:0] write_value=context_write ? context_write_data : WriteData;
		integer index;
		always @(posedge fast_clock) begin
			if (reset) begin
				previous_clock <= 0;
				LinkRegister <= 0;
				for (index=0; index<32; index=index+1) regBank[index] <= 0;
			end else begin
				previous_clock <= clock;
				if (write_register) regBank[write_address] <= write_value;
				if (context_link_write) LinkRegister <= context_link_data;
				else if (clock && !previous_clock && store_link_signal)
					LinkRegister <= new_LinkValue;
			end
		end
		// CTX owns the halted datapath, so snapshot reads can share the Rh mux.
		assign context_read_data = rh_read_value;
		assign context_link = LinkRegister;
	end else begin : legacy_writes
		assign context_read_data = 32'd0;
		assign context_link = 32'd0;
	always@(posedge clock) begin
		// If should write
		if ( store_reg_signal ) begin
			regBank[RdAddress] <= WriteData; // Write
		end
					
		if ( store_link_signal ) begin
			LinkRegister <= new_LinkValue;
		end
	end
	end endgenerate
	
	
	always @ (posedge fast_clock) begin
		
		r31_value <= regBank[31];
		r4_value <= regBank[4];
		
		// Keep the retiring instruction's operands stable through its flags/PC edge.
		if (!SOFTWARE_OS || !clock) begin
			RhValue <= rh_read_value;
			RoValue <= regBank[RoAddress];
			RdValue <= regBank[RdAddress];
			LinkValue <= LinkRegister;
		end
		
	end
	
endmodule
