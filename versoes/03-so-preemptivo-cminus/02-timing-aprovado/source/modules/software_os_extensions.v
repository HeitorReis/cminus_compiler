// Atomic mechanisms only. Software supplies both absolute context addresses.
// Context: r0..r31, continuation PC, dedicated link, flags (35 words).
module software_os_extensions #(
    parameter RAM_ADDR_WIDTH=11,
    parameter PREEMPT_OS=0, PREEMPT_QUANTUM=1000,
    parameter RAM_WORDS=2**RAM_ADDR_WIDTH
)(
    input fast_clock, clock, reset,
    input [31:0] instruction, pc, rh_value, ro_value,
    input write_condition,
    input [3:0] flags,
    input [31:0] link,
    output hold_pc, busy, resume,
    output reg [31:0] resume_pc,
    output restore_flags,
    output reg [3:0] resume_flags,
    output [4:0] register_read_addr,
    input [31:0] register_read_data,
    output register_write,
    output [4:0] register_write_addr,
    output [31:0] register_write_data,
    output link_write,
    output memory_active, memory_write,
    output [RAM_ADDR_WIDTH-1:0] memory_addr,
    output reg [31:0] memory_write_data,
    input [31:0] memory_read_data,
    input rx_valid,
    input [31:0] rx_data,
    output rx_ready,
    output tx_valid,
    output [31:0] tx_data,
    input tx_ready,
    // Optional inputs are ignored completely in the cooperative profile.
    input memory_fault, pc_fault, division_zero, division_busy,
    input instruction_complete,
    output instruction_block, user_mode,
    output reg [31:0] mapped_base,
    output cache_write,
    output [8:0] cache_addr,
    output [31:0] cache_data
);
    localparam IDLE=0, SAVE=1, LOAD_ISSUE=2, LOAD_WAIT=3,
               LOAD_APPLY=4, IO=5, IO_WRITE=6, DONE=7,
               LIT_ISSUE=8, LIT_WAIT=9, LIT_APPLY=10;
    localparam [31:0] LAST_BASE=RAM_WORDS-35;
    reg [3:0] state;
    reg previous_clock;
    reg [5:0] index;
    reg [31:0] save_base, load_base, saved_pc, saved_link;
    reg [3:0] saved_flags;
    reg [4:0] result_register;
    reg [31:0] result_value, send_value;
    reg receive_operation, status_operation, context_operation;
    reg in_user, armed, mapped_valid, automatic_context;
    reg [31:0] armed_save, armed_kernel, last_cause;
    // Units: completed user CPU instruction boundaries, NOT 50-MHz ticks.
    // Stalled DIV cycles do not consume quantum; predicated-off instructions do.
    reg [31:0] user_boundaries;
    reg [14:0] literal_address;

    wire cpu_rise=clock && !previous_clock;
    wire cpu_fall=!clock && previous_clock;
    wire type10=instruction[27:26]==2'b10 && instruction[25:24]==2'b00;
    wire ctx=type10 && instruction[23:20]==4'd1 &&
             instruction[19:15]==0 && instruction[4:0]==0;
    wire poll=type10 && instruction[23:20]==4'd2 && instruction[14:0]==0;
    wire send=type10 && instruction[23:20]==4'd3 && instruction[9:0]==0;
    wire available=type10 && instruction[23:20]==4'd4 && instruction[14:0]==0;
    wire arm=type10 && instruction[23:20]==5 &&
             instruction[19:15]==0 && instruction[4:0]==0;
    wire map=type10 && instruction[23:20]==6 &&
             instruction[19:15]==0 && instruction[9:0]==0;
    wire install=type10 && instruction[23:20]==7 &&
             instruction[19:15]==0 && instruction[4:0]==0;
    wire trap=type10 && instruction[23:20]==8 &&
             instruction[19:15]==0 && instruction[4:0]==0;
    wire cause=type10 && instruction[23:20]==9 && instruction[14:0]==0;
    // Opt-in compact kernel literal:15-bit absolute physical RAM address.
    wire literal=type10 && instruction[23:20]==10;
    wire any_type10=instruction[27:26]==2'b10;
    wire control_request=PREEMPT_OS && any_type10 && write_condition;
    wire request=((ctx || poll || send || available) && write_condition) || control_request;
    assign user_mode=PREEMPT_OS && in_user;
    wire forbidden=user_mode && write_condition &&
        ((any_type10 && !trap) ||
         (instruction[27:26]==0 && (instruction[23:20]==9 || instruction[23:20]==10)));
    // Case equality safely ignores unconnected optional fault ports in old benches.
    wire fault=user_mode && ((pc_fault===1'b1) || !mapped_valid || forbidden ||
        (write_condition && ((memory_fault===1'b1) || (division_zero===1'b1))));
    wire syscall=user_mode && trap && write_condition;
    wire expired=user_boundaries>=PREEMPT_QUANTUM;
    wire exception=user_mode && !(division_busy===1'b1) && (fault || syscall || expired);
    // An unarmed dispatch fails closed: hold without executing or corrupting RAM.
    assign instruction_block=PREEMPT_OS && (busy || exception || request);
    assign cache_write=PREEMPT_OS && !reset && state==IDLE && cpu_rise &&
        !user_mode && write_condition && install && rh_value<=511;
    assign cache_addr=rh_value[8:0];
    assign cache_data=ro_value;
    wire map_valid=rh_value==1536 || rh_value==1632 || rh_value==1728 || rh_value==1824 ||
        rh_value==1920 || rh_value==2016 || rh_value==2112 || rh_value==2208 ||
        rh_value==2304 || rh_value==2400;
    // Compare before adding, so a 32-bit address overflow cannot pass validation.
    wire bases_valid=rh_value<=LAST_BASE && ro_value<=LAST_BASE;
    wire ranges_valid=rh_value==ro_value || rh_value+32'd34<ro_value ||
                      ro_value+32'd34<rh_value;

    assign busy=state!=IDLE;
    assign hold_pc=!reset && (request || busy || exception);
    assign resume=state==DONE && !reset;
    assign restore_flags=resume && context_operation;
    assign register_read_addr=index[4:0];
    assign register_write=!reset && ((state==LOAD_APPLY && index<32) || state==IO_WRITE || state==LIT_APPLY);
    assign register_write_addr=(state==IO_WRITE || state==LIT_APPLY) ? result_register : index[4:0];
    assign register_write_data=state==IO_WRITE ? result_value : memory_read_data;
    assign link_write=!reset && state==LOAD_APPLY && index==33;
    assign memory_active=state==SAVE || state==LOAD_ISSUE ||
                         state==LOAD_WAIT || state==LOAD_APPLY ||
                         state==LIT_ISSUE || state==LIT_WAIT || state==LIT_APPLY;
    assign memory_write=!reset && state==SAVE;
    wire [31:0] full_memory_addr=(state==LIT_ISSUE || state==LIT_WAIT || state==LIT_APPLY)
        ? {17'd0,literal_address} : (state==SAVE ? save_base : load_base)+index;
    assign memory_addr=full_memory_addr[RAM_ADDR_WIDTH-1:0];
    assign rx_ready=!reset && state==IO && receive_operation;
    assign tx_valid=!reset && state==IO && !receive_operation && !status_operation;
    assign tx_data=send_value;

    always @* begin
        case (index)
            32: memory_write_data=saved_pc;
            33: memory_write_data=saved_link;
            34: memory_write_data={28'd0,saved_flags};
            default: memory_write_data=register_read_data;
        endcase
    end

    always @(posedge fast_clock) begin
        if (reset) begin
            state<=IDLE;
            previous_clock<=0;
            index<=0;
            save_base<=0; load_base<=0;
            saved_pc<=0; saved_link<=0; saved_flags<=0;
            resume_pc<=0; resume_flags<=0;
            result_register<=0; result_value<=0; send_value<=0;
            receive_operation<=0; status_operation<=0; context_operation<=0;
            in_user<=0; armed<=0; mapped_valid<=0; automatic_context<=0;
            armed_save<=0; armed_kernel<=0; mapped_base<=0;
            user_boundaries<=0; last_cause<=0;
            literal_address<=0;
        end else begin
            previous_clock<=clock;
            if (PREEMPT_OS && state==IDLE && cpu_fall && user_mode &&
                instruction_complete===1'b1 && !exception && !request && !expired)
                user_boundaries<=user_boundaries+1'b1;
            case (state)
                IDLE: if (cpu_rise && (request || exception)) begin
                    resume_pc<=pc+32'd1;
                    context_operation<=0;
                    automatic_context<=0;
                    if (exception) begin
                        if (armed) begin
                            save_base<=armed_save; load_base<=armed_kernel;
                            // Synchronous faults and syscall beat timer expiry.
                            saved_pc<=(!fault && syscall) ? pc+32'd1 : pc;
                            saved_link<=link; saved_flags<=flags;
                            last_cause<=fault ? 32'd2 : (syscall ? 32'd1 : 32'd0);
                            context_operation<=1; automatic_context<=1;
                            index<=0; state<=SAVE;
                        end
                    end else if (PREEMPT_OS && user_mode) begin
                        // Never service user privileged operations through IO.
                    end else if (ctx) begin
                        if (bases_valid && ranges_valid) begin
                            save_base<=rh_value;
                            load_base<=ro_value;
                            saved_pc<=pc+32'd1;
                            saved_link<=link;
                            saved_flags<=flags;
                            context_operation<=1;
                            index<=0;
                            state<=SAVE;
                        end else begin
                            result_register<=0;
                            result_value<=32'hfffffff2; // -EFAULT, no RAM writes.
                            state<=IO_WRITE;
                        end
                    end else if (PREEMPT_OS && !(poll || send || available)) begin
                        // Canonical privileged controls return status only in r0.
                        result_register<=cause ? instruction[19:15] : 5'd0;
                        result_value<=32'hffffffea; // -EINVAL, including bad encoding.
                        state<=IO_WRITE;
                        if (arm) begin
                            if (bases_valid && rh_value!=ro_value && ranges_valid) begin
                                armed_save<=rh_value; armed_kernel<=ro_value;
                                armed<=1; result_value<=0;
                            end else result_value<=32'hfffffff2; // -EFAULT
                        end else if (map) begin
                            if (map_valid) begin
                                mapped_base<=rh_value; mapped_valid<=1; result_value<=0;
                            end else result_value<=32'hfffffff2;
                        end else if (install) begin
                            result_value<=rh_value<=511 ? 32'd0 : 32'hfffffff2;
                        end else if (cause) result_value<=last_cause;
                        else if (literal) begin
                            if ({17'd0,instruction[14:0]}<RAM_WORDS) begin
                                literal_address<=instruction[14:0];
                                result_register<=instruction[19:15]; state<=LIT_ISSUE;
                            end else result_value<=32'hfffffff2;
                        end
                    end else begin
                        result_register<=instruction[19:15];
                        receive_operation<=poll;
                        status_operation<=available;
                        send_value<=rh_value;
                        state<=IO;
                    end
                end
                SAVE: if (index==34) begin
                    index<=0;
                    state<=LOAD_ISSUE;
                end else index<=index+1'b1;
                LOAD_ISSUE: state<=LOAD_WAIT;
                LOAD_WAIT: state<=LOAD_APPLY;
                LOAD_APPLY: begin
                    if (index==32) resume_pc<=memory_read_data;
                    if (index==34) begin
                        resume_flags<=memory_read_data[3:0];
                        state<=DONE;
                    end else begin
                        index<=index+1'b1;
                        state<=LOAD_ISSUE;
                    end
                end
                IO: begin
                    // Each attempt occupies exactly one fast-clock handshake.
                    result_value<=receive_operation ? 32'hffffffff : 32'd0;
                    if (status_operation) begin
                        result_value<=0;
                        if (rx_valid) result_value<=1;
                    end else if (receive_operation) begin
                        if (rx_valid) result_value<=rx_data;
                    end else if (tx_ready) result_value<=32'd1;
                    state<=IO_WRITE;
                end
                IO_WRITE: state<=DONE;
                LIT_ISSUE: state<=LIT_WAIT;
                LIT_WAIT: state<=LIT_APPLY;
                LIT_APPLY: state<=DONE;
                // PC and flags consume DONE on the falling CPU edge first.
                DONE: if (cpu_fall) begin
                    state<=IDLE;
                    if (PREEMPT_OS && context_operation) begin
                        if (automatic_context) in_user<=0;
                        else if (resume_pc>=8192) in_user<=1;
                        user_boundaries<=0;
                    end
                end
                default: state<=IDLE;
            endcase
        end
    end
endmodule
