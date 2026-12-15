module PC_main (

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
	localparam PREEMPT_OS=1;
	
	initial begin
		instruction_address <= 32'b0;
	end
	
	generate if (PREEMPT_OS) begin : preempt_pc
		reg previous_clock;
		// Atualiza o PC no clock rápido para sincronizar com a restauração do contexto.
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
	end endgenerate
	
endmodule
