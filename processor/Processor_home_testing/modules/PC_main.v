module PC_main #(parameter SOFTWARE_OS=0, parameter PREEMPT_OS=0) (

	input [31:0] branch_value,
	input [31:0] link_value,
	
	input should_branch,
	input write_condition,
	input should_branch_to_link,
	input is_immediate,
	
	input halt_temporarily_signal,
	input clock, fast_clock,
	
	input reset,
	
	output reg unsigned [31:0] instruction_address,
	input context_hold,
	input context_load,
	input [31:0] context_pc
);
	
	initial begin
		instruction_address <= 32'b0;
	end
	
	generate if (PREEMPT_OS) begin : preempt_pc
		reg previous_clock;
		// Detect the CPU falling edge in CLOCK_50, so PC and resume data
		// share a clock domain and do not have a same-edge hold crossing.
		always @(posedge fast_clock or posedge reset) begin
			if (reset) begin previous_clock<=0; instruction_address<=0; end
			else begin
				previous_clock<=clock;
				if (!clock && previous_clock) begin
					if (context_load) instruction_address<=context_pc;
					else if (!halt_temporarily_signal && !context_hold) begin
						if (write_condition && should_branch) begin
							if (should_branch_to_link) instruction_address<=link_value;
							else if (is_immediate) instruction_address<=instruction_address+branch_value;
							else instruction_address<=branch_value;
						end else instruction_address<=instruction_address+1'b1;
					end
				end
			end
		end
	end else if (SOFTWARE_OS) begin : software_pc
		always @(negedge clock or posedge reset) begin
			if (reset) instruction_address <= 0;
			else if (context_load) instruction_address <= context_pc;
			else if (!halt_temporarily_signal && !context_hold) begin
				if (write_condition && should_branch) begin
					if (should_branch_to_link) instruction_address <= link_value;
					else if (is_immediate) instruction_address <= instruction_address + branch_value;
					else instruction_address <= branch_value;
				end else instruction_address <= instruction_address + 1'b1;
			end
		end
	end else begin : legacy_pc
	always @(negedge clock) begin
		 if (reset) begin
			  // Use non-blocking assignment for reset.
			  instruction_address <= 32'b0;
		 end
		 else if (SOFTWARE_OS && context_load) begin
			instruction_address <= context_pc;
		 end
		 else if ((~halt_temporarily_signal) && !(SOFTWARE_OS && context_hold)) begin
				// Use a clear if-else structure to prioritize branch over increment.
				if (write_condition && should_branch) begin
					if (should_branch_to_link) begin
						 // Branch to the link register value
						 instruction_address <= link_value;
					end else if (is_immediate) begin
						 // Branch to a calculated offset (PC-relative)
						 instruction_address <= instruction_address + branch_value;
					end else begin
						instruction_address <= branch_value;
					end
				end 
				else begin
					// Default behavior: increment the PC
					instruction_address <= instruction_address + 1;
				end
		 end
	end
	end endgenerate
	
endmodule
