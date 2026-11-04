module integrated #(
	parameter SOFTWARE_OS=0,
	parameter PREEMPT_OS=0, PREEMPT_QUANTUM=1000,
	parameter ROM_ADDR_WIDTH=PREEMPT_OS ? 13 : (SOFTWARE_OS ? 12 : 10),
	parameter RAM_ADDR_WIDTH=PREEMPT_OS ? 12 : (SOFTWARE_OS ? 11 : 6),
	parameter ROM_MIF="modules/program.mif", ROM_HEX="",
	parameter DATA_MIF="", DATA_HEX="",
	parameter RAM_WORDS=PREEMPT_OS ? 3072 : (2**RAM_ADDR_WIDTH)
)(

	input clock,
	input fast_clock,
	input reset,
	
	input peripheral_signal,
	input [31:0] peripheral_value,
	
	output write_condition,
	
	output [31:0] output0,
	output [31:0] output1,
	output [31:0] output2, //assign output2 = output_value;	
	output [31:0] output3, //assign output3 = current_instr_addr;
	output [31:0] pc,
	
	output [31:0] test0,
	output [31:0] test1,
	output [31:0] test2,
	output [31:0] test3,
	input rx_valid,
	input [31:0] rx_data,
	output rx_ready,
	output tx_valid,
	output [31:0] tx_data,
	input tx_ready

);

	localparam CORE_SOFTWARE=SOFTWARE_OS || PREEMPT_OS;

	// Values
	wire [31:0] extended_immediate;
	wire [31:0] current_link_value;
	wire [31:0] alu_result;
	wire [31:0] ram_output;
	wire [31:0] rh_value;
	wire [31:0] ro_value;
//	wire [31:0] rd_value;
	wire [31:0] op2_value;
	wire [31:0] r4_value;
	wire [31:0] r31_value;
	wire [31:0] output_value;
	wire [31:0] WriteData;

	// Codes
	wire [1:0] TypeCode;
	wire Load_bit;
	wire should_store_link;
	wire is_immediate;
	wire [3:0] OpCode;
	wire should_use_data_memory;
	wire [3:0] CondField;
	wire set_cond_bit;
	wire should_branch;
	wire should_branch_to_link;
	wire [31:0] current_instr_code;
	wire zero_bit;
	wire neg_bit;
	wire halt_temporarily_signal;
	wire is_load_instruction; // Data Memory
 	wire store_condition; // Data Memory
	wire store_link_signal; // Register Bank
	wire store_reg_signal; // Register Bank
	wire output_signal; // Output
	wire update_output_reg_signal;
	
	// Addresses
	wire [4:0] rh_addr;
	wire [4:0] ro_addr;
	wire [4:0] rd_addr;
	wire [31:0] current_instr_addr;
	wire os_hold, os_busy, os_resume, os_restore_flags;
	wire [31:0] os_pc;
	wire [3:0] current_flags, os_flags;
	wire [4:0] os_read_addr, os_write_addr;
	wire [31:0] os_read_data, os_write_data, os_link;
	wire os_reg_write, os_link_write, os_memory_active, os_memory_write;
	wire [RAM_ADDR_WIDTH-1:0] os_memory_addr;
	wire [31:0] os_memory_data;
	wire preempt_block, user_mode, cache_write;
	wire [31:0] mapped_base, cache_data;
	wire [8:0] cache_addr;
	wire division_busy;
	wire [31:0] data_address=(PREEMPT_OS && user_mode && ro_value>=64 && ro_value<=159)
		? mapped_base+(ro_value-32'd64) : ro_value;
	wire memory_fault=PREEMPT_OS && user_mode && TypeCode==2'b01 &&
		!(ro_value>=64 && ro_value<=159);
	wire pc_fault=PREEMPT_OS && user_mode &&
		(current_instr_addr<8192 || current_instr_addr>8703);
	wire division_zero=PREEMPT_OS && user_mode && TypeCode==0 && OpCode==3 &&
		(is_immediate ? extended_immediate==0 : ro_value==0);
	wire os_block=CORE_SOFTWARE && (os_busy || preempt_block);
	wire div_hold, div_write;
	wire [31:0] div_result;
	wire flags_hold=CORE_SOFTWARE && (os_block || TypeCode==2'b10 || div_hold);

	generate if (CORE_SOFTWARE) begin : software_division
		localparam IDLE=0, WAIT_RESULT=1, READY=2, COMMIT=3;
		reg [1:0] phase;
		reg previous_clock;
		wire cpu_rise=clock && !previous_clock;
		wire cpu_fall=!clock && previous_clock;
		wire request=TypeCode==0 && OpCode==3 && write_condition;
		wire done;
		wire start=cpu_rise && request && phase==IDLE && !preempt_block;
		assign division_busy=phase!=IDLE;
		assign div_hold=request && phase!=COMMIT;
		assign div_write=!request || phase==READY;
		software_os_divider divide(.clock(fast_clock), .reset(reset), .start(start),
			.dividend(rh_value), .divisor(is_immediate ? extended_immediate : ro_value),
			.done(done), .quotient(div_result));
		always @(posedge fast_clock) begin
			if(reset) begin phase<=IDLE; previous_clock<=0; end
			else begin
				previous_clock<=clock;
				case(phase)
					IDLE: if(start) phase<=WAIT_RESULT;
					WAIT_RESULT: if(done) phase<=READY;
					READY: if(cpu_rise) phase<=COMMIT;
					COMMIT: if(cpu_fall) phase<=IDLE;
				endcase
			end
		end
	end else begin : legacy_division
		assign div_hold=0, div_write=1, div_result=0, division_busy=0;
	end endgenerate

	generate if (CORE_SOFTWARE) begin : software_extensions
		software_os_extensions #(.RAM_ADDR_WIDTH(RAM_ADDR_WIDTH),
			.RAM_WORDS(RAM_WORDS), .PREEMPT_OS(PREEMPT_OS), .PREEMPT_QUANTUM(PREEMPT_QUANTUM)) extensions(
			.fast_clock(fast_clock), .clock(clock), .reset(reset),
			.instruction(current_instr_code), .pc(current_instr_addr),
			.rh_value(rh_value), .ro_value(ro_value), .write_condition(write_condition),
			.flags(current_flags), .link(os_link), .hold_pc(os_hold), .busy(os_busy),
			.resume(os_resume), .resume_pc(os_pc),
			.restore_flags(os_restore_flags), .resume_flags(os_flags),
			.register_read_addr(os_read_addr), .register_read_data(os_read_data),
			.register_write(os_reg_write), .register_write_addr(os_write_addr),
			.register_write_data(os_write_data), .link_write(os_link_write),
			.memory_active(os_memory_active), .memory_write(os_memory_write),
			.memory_addr(os_memory_addr), .memory_write_data(os_memory_data),
			.memory_read_data(ram_output), .rx_valid(rx_valid), .rx_data(rx_data),
			.rx_ready(rx_ready), .tx_valid(tx_valid), .tx_data(tx_data), .tx_ready(tx_ready),
			.memory_fault(memory_fault), .pc_fault(pc_fault), .division_zero(division_zero),
			.division_busy(division_busy),
			.instruction_complete(!div_hold && !halt_temporarily_signal),
			.instruction_block(preempt_block), .user_mode(user_mode), .mapped_base(mapped_base),
			.cache_write(cache_write), .cache_addr(cache_addr), .cache_data(cache_data)
		);
	end else begin : no_software_extensions
		assign os_hold=0, os_busy=0, os_resume=0, os_restore_flags=0;
		assign os_pc=0, os_flags=0, os_read_addr=0, os_write_addr=0;
		assign os_reg_write=0, os_link_write=0, os_write_data=0;
		assign os_memory_active=0, os_memory_write=0, os_memory_addr=0, os_memory_data=0;
		assign rx_ready=0, tx_valid=0, tx_data=0;
		assign preempt_block=0, user_mode=0, mapped_base=0;
		assign cache_write=0, cache_addr=0, cache_data=0;
	end endgenerate

	// Assignments
	assign output0 = r31_value;
	assign output1 = peripheral_value;
	assign output2 = output_value;	
	assign output3 = current_instr_addr;
	assign pc = current_instr_addr;
	
	assign test0 = WriteData;
	assign test1 = alu_result;
	assign test2 = ram_output;
	assign test3 = {32{is_load_instruction}};
	
	// UC
	ControlUnit integrated0(

		
		// A forbidden user IN must not latch the legacy peripheral wait.
		.instruction((PREEMPT_OS && user_mode && current_instr_code[27:26]==0 &&
			current_instr_code[23:20]==9) ?
			{current_instr_code[31:24],4'd8,current_instr_code[19:0]} : current_instr_code),
		.peripheral_signal(peripheral_signal),
		.halt_temporarily_signal(halt_temporarily_signal),
		.clock(clock), .fast_clock(fast_clock),
		.reset(reset),
		
		// Output register bank
		.TypeCode(TypeCode),
		.Load(Load_bit),
		.should_store_link(should_store_link),
		.Rh(rh_addr),
		.Ro(ro_addr),
		.Rd(rd_addr),
		
		// Output ALU Control
		.extended_immediate(extended_immediate),
		.is_immediate(is_immediate),
		.OpCode(OpCode),
		// output [1:0] TypeCode,
		
		
		// Output Data Memory
		// output WriteCondition,
		// output Load,
		// output [1:0] TypeCode,
		.should_use_data_memory(should_use_data_memory),
		
		// Output CPSR Module
		.CondField(CondField),
		.set_cond_bit(set_cond_bit), // Set Condition
		
		
		// Output PC
		.should_branch(should_branch),
		// output WriteCondition,
		.should_branch_to_link(should_branch_to_link)
	);
	
	PC_main #(.SOFTWARE_OS(CORE_SOFTWARE), .PREEMPT_OS(PREEMPT_OS)) integrated1(

		// Branch ALU returns operand2 unchanged. Bypass the unrelated ALU mux
		// in the software profile, keeping the original branch calculation.
		.branch_value(CORE_SOFTWARE ? (is_immediate ? extended_immediate : ro_value) : alu_result),
		.link_value(current_link_value), // RegBank
		
		.should_branch(should_branch),
		.write_condition(write_condition),
		.should_branch_to_link(should_branch_to_link),
		.is_immediate(is_immediate),
		
		.halt_temporarily_signal(halt_temporarily_signal),
		.clock(clock),
		.fast_clock(fast_clock),
		
		.reset(reset),
		
		.instruction_address(current_instr_addr),
		.context_hold(os_hold || div_hold), .context_load(os_resume), .context_pc(os_pc)
	);
	
	InstructionMemory #(.ADDR_WIDTH(ROM_ADDR_WIDTH), .MIF_FILE(ROM_MIF), .HEX_FILE(ROM_HEX),
		.PREEMPT_OS(PREEMPT_OS)) integrated2(
		.addr(current_instr_addr[ROM_ADDR_WIDTH-1:0]),
		.clock(clock),
		.fast_clock(fast_clock),
		.instruction(current_instr_code), .full_pc(current_instr_addr),
		.cache_write(cache_write), .cache_write_addr(cache_addr), .cache_write_data(cache_data)
	);
	
	mux_write_in_reg integrated7(
		.ram_output(ram_output), .alu_result(alu_result),
		.is_load_instruction(is_load_instruction), .WriteData(WriteData)
	);
	
	assign store_link_signal = write_condition & should_store_link & ~os_block;
	assign store_reg_signal = write_condition & ((TypeCode == 2'b00) | ( (TypeCode == 2'b01) & Load_bit )) & ~os_block & div_write;
	
	registerBank #(.SOFTWARE_OS(CORE_SOFTWARE)) integrated3(

		// Addresses
		.RhAddress(rh_addr),
		.RoAddress(ro_addr),
		.RdAddress(rd_addr),
		
		// Values
		.WriteData(WriteData),
		.new_LinkValue(current_instr_addr + 32'd1),
		
		// Codes
		.store_link_signal(store_link_signal),
		.store_reg_signal(store_reg_signal),
		
		
		
		// Clock
		.clock(clock), .fast_clock(fast_clock),
		
		.reset(reset),
		
		// Outputs
		.RhValue(rh_value),
		.RoValue(ro_value),
		.RdValue(), // Testing
		
		.LinkValue(current_link_value),
		
		// Test
		.r4_value(r4_value),
		.r31_value(r31_value),
		.context_read(os_memory_active), .context_read_addr(os_read_addr),
		.context_read_data(os_read_data), .context_link(os_link),
		.context_write(os_reg_write), .context_write_addr(os_write_addr), .context_write_data(os_write_data),
		.context_link_write(os_link_write), .context_link_data(ram_output)
	);
	
	ALUControl #(.SOFTWARE_OS(CORE_SOFTWARE)) integrated4(

		// Codes
		.OpCode(OpCode),
		.TypeCode(TypeCode),
		.is_immediate(is_immediate),
		
		// Values
		.immediate_value(extended_immediate),
		.RhValue(rh_value),
		.RoValue(ro_value),
		.peripheral_value(peripheral_value),
		.software_div_result(div_result),
		
		// Outputs
		.zero(zero_bit),
		.negative(neg_bit),
		.result(alu_result),
		
		.r1_value(), // A
		.r2_value(op2_value) // B
	);
	
	assign update_output_reg_signal = (OpCode == 4'b1010) & (TypeCode == 2'b00) &
		(!CORE_SOFTWARE || (write_condition && !os_block));
	
	output_manager integrated8(
	
		.clock(clock), .fast_clock(fast_clock), // CLK
		.update_output_reg_signal(update_output_reg_signal), // Signals
		
		.value(alu_result), // Input
		
		.output_value(output_value) // Output

	);
	

	CPSR_module #(.SOFTWARE_OS(CORE_SOFTWARE)) integrated5(

		.ALUresult(alu_result),
		
		.set_cond_bit(set_cond_bit),
		
		.zero(zero_bit),
		.negative(neg_bit),
		
		.Cond_field(CondField),
		
		.clock(clock),
		
		.write_condition(write_condition),
		
		.current_flags(current_flags),
		.reset(reset), .context_hold(flags_hold),
		.context_load(os_restore_flags), .context_flags(os_flags)
		
	);
	
	assign store_condition = write_condition & (~Load_bit) & (TypeCode == 2'b01) & ~os_block;
	
	DataMemory #(.DATA_WIDTH(CORE_SOFTWARE ? 32 : 64), .ADDR_WIDTH(RAM_ADDR_WIDTH),
		.SOFTWARE_OS(CORE_SOFTWARE), .RAM_WORDS(RAM_WORDS),
		.MIF_FILE(DATA_MIF), .HEX_FILE(DATA_HEX)) integrated6(
		// STORE transfers Rh unchanged; skip the arithmetic result selector.
		.new_data(CORE_SOFTWARE ? rh_value : alu_result),
		.mem_addr(data_address[RAM_ADDR_WIDTH-1:0]),
		.write_addr(data_address[RAM_ADDR_WIDTH-1:0]),
		.clock(clock),
		.fast_clock(fast_clock),
		.we(store_condition),
		
		.ram_output(ram_output), .reset(reset),
		.context_active(os_memory_active), .context_write(os_memory_write),
		.context_addr(os_memory_addr), .context_data(os_memory_data)
	);
	
	assign is_load_instruction = (TypeCode == 2'b01) && Load_bit;
	
	
endmodule
