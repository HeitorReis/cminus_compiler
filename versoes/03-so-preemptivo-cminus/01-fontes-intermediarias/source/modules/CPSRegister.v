module CPSRegister #(parameter SOFTWARE_OS=0) (
	// Set Condition code
	input should_set,
	input write_condition,
	
	// CPSR bits to be updated
	input [3:0] new_states,
	
	input clock,
	
	output reg [3:0] current_states_reg,
	input reset,
	input context_hold,
	input context_load,
	input [3:0] context_flags
	
);

	generate if (SOFTWARE_OS) begin : software_flags
		always @(negedge clock or posedge reset) begin
			if (reset) current_states_reg <= 0;
			else if (context_load) current_states_reg <= context_flags;
			else if (!context_hold && should_set && write_condition)
				current_states_reg <= new_states;
		end
	end else begin : legacy_flags
	always@( negedge clock ) begin
			
		if (SOFTWARE_OS && reset) current_states_reg <= 4'd0;
		else if (SOFTWARE_OS && context_load) current_states_reg <= context_flags;
		else if (!(SOFTWARE_OS && context_hold) && should_set & write_condition) begin
		
			current_states_reg <= new_states;
			
		end
		
	end
	end endgenerate

endmodule
