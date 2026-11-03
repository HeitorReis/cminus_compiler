module microos_core #(
    parameter ROM_HEX = "", parameter DATA_HEX = "",
    parameter ROM_MIF = "../../operating_system/build/rom.mif", DATA_MIF = "../../operating_system/build/ram.mif",
    parameter BASE0=0, BASE1=1024, BASE2=2048, BASE3=3072,
    parameter LENGTH0=1024, LENGTH1=1024, LENGTH2=1024, LENGTH3=1024
)(
    input clock, input reset,
    input cmd_valid, output cmd_ready, input [7:0] cmd_opcode,
    input [7:0] cmd_length, input [383:0] cmd_payload,
    output reg rsp_valid, input rsp_ready, output reg rsp_error,
    output reg [7:0] rsp_length, output reg [383:0] rsp_payload,
    output reg [31:0] console_value,
    output reg trace_valid, output reg [1:0] trace_pid,
    output reg [31:0] trace_pc, trace_instruction,
    output reg trace_reg_we, output reg [4:0] trace_rd,
    output reg [31:0] trace_reg_data, output reg [1:0] trace_flags,
    output reg trace_mem_we, output reg [9:0] trace_mem_addr,
    output reg [31:0] trace_mem_data, output reg [2:0] trace_task_state
);
    localparam UNUSED=0, READY=1, RUNNING=2, BLOCKED=3, TERMINATED=4;
    localparam BOOT_REG=0, BOOT_RAM=1, BOUNDARY=2, FETCH=3, FETCH_WAIT=4,
        DECODE=5, RH_WAIT=6, RH_GET=7, RO_WAIT=8, RO_GET=9, EXEC=10,
        LOAD_WAIT=11, LOAD_GET=12, COMMIT=13, DIV_WAIT=14,
        ARG_WAIT=15, ARG_GET=16, SERVICE=17, SELECT=18,
        CMD=19, REG_WAIT=20, REG_GET=21, MEM_WAIT=22, MEM_GET=23,
        MEM_WRITE=24, START_REG=25, START_READ=26, START_WAIT=27,
        START_COPY=28, REPLY=29, SP_WAIT=30, SP_GET=31, EVENT_WAIT=32, EVENT_GET=33,
        EVENT_A1_WAIT=34, EVENT_A1_GET=35, STATUS_APPEND=36,
        TERM_STORE=37, START_CLEAR=38, STATUS_WAIT=39;
    reg [5:0] phase;
    reg [2:0] task_state [0:3];
    // Checked destinations need 13 bits (4096 is the fall-through sentinel).
    reg [12:0] task_pc [0:3], task_link [0:3];
    reg at_end [0:3];
    reg [1:0] task_flags [0:3];
    reg [7:0] token [0:3];
    reg [9:0] pending_service [0:3];
    reg pending_legacy [0:3];
    reg [4:0] return_rd [0:3];
    reg return_we [0:3];
    reg [1:0] pid, selected, event_cursor;
    reg [2:0] search_count;
    reg [9:0] counter;
    reg [31:0] ir, a, b, result;
    reg [12:0] instruction_pc, next_pc;
    reg execute_condition, reg_write, mem_write, link_write, flags_write;
    reg [9:0] physical_addr;
    reg [9:0] service_id;
    reg [31:0] arg1;
    reg event_index;
    reg legacy_io, legacy_output;
    reg [7:0] request_op, request_len;
    // Supported commands use at most 44 bytes (MEM_WRITE header + ten words).
    reg [351:0] request_data;
    reg [1:0] command_pid;
    reg [9:0] command_addr;
    reg [3:0] word_count, word_index;
    reg [31:0] fault;
    reg [6:0] rf_addr;
    reg rf_we;
    reg [31:0] rf_wdata;
    wire [31:0] rf_rdata, rom_data, initial_data, ram_rdata;
    reg [9:0] ram_addr, init_addr;
    reg ram_we;
    reg [31:0] ram_wdata;
    wire [31:0] code_base = base(pid);
    wire [31:0] code_length = length(pid);
    wire [32:0] code_address = {1'b0, code_base} + {1'b0, task_pc[pid]};
    wire [31:0] op2 = ir[25] ? {{22{ir[9]}}, ir[9:0]} : b;
    wire [1:0] kind = ir[27:26];
    wire [3:0] operation = ir[23:20];
    wire canonical_sys = ir[31:10] == 22'h020000;
    wire valid_instruction = ir[31:28] <= 6 &&
        (kind==2 || ir[25] || ir[4:0]==0) &&
        ((kind == 0 && operation <= 10) ||
         (kind == 1 && operation <= 1 && !ir[25]) ||
         (kind == 3 && (operation == 0 || operation == 4 || operation == 8 || operation == 12)) ||
         (kind == 2 && canonical_sys));
    wire divider_start = phase == EXEC && execute_condition && kind == 0 && operation == 3 && op2 != 0;
    wire divider_done, divider_busy;
    wire [31:0] quotient;
    integer i;

    function [31:0] base;
        input [1:0] p;
        case(p) 0:base=BASE0; 1:base=BASE1; 2:base=BASE2; 3:base=BASE3; endcase
    endfunction
    function [31:0] length;
        input [1:0] p;
        case(p) 0:length=LENGTH0; 1:length=LENGTH1; 2:length=LENGTH2; 3:length=LENGTH3; endcase
    endfunction
    function [9:0] partition;
        input [1:0] p;
        case(p) 0:partition=128; 1:partition=352; 2:partition=576; 3:partition=800; endcase
    endfunction
    function condition;
        input [3:0] cond; input [1:0] flags;
        case(cond)
            0:condition=1; 1:condition=flags[0]; 2:condition=!flags[0];
            3:condition=!flags[0]&&!flags[1]; 4:condition=flags[0]||!flags[1];
            5:condition=flags[1]; 6:condition=flags[0]||flags[1]; default:condition=0;
        endcase
    endfunction
    microos_registers registers(clock, rf_addr, rf_we, rf_wdata, rf_rdata);
    microos_memory #(.ROM_HEX(ROM_HEX), .DATA_HEX(DATA_HEX), .ROM_MIF(ROM_MIF), .DATA_MIF(DATA_MIF))
        memory(clock, code_address[11:0], rom_data, init_addr, initial_data, ram_addr, ram_we, ram_wdata, ram_rdata);
    microos_divider divider(clock, reset, divider_start, a, op2, divider_busy, divider_done, quotient);
    assign cmd_ready = phase == BOUNDARY && !rsp_valid;

    // A single read port is shared by execution, context initialization and diagnostics.
    always @* begin
        rf_addr = {pid, ir[14:10]}; rf_we=0; rf_wdata=0;
        ram_addr=physical_addr; ram_we=0; ram_wdata=a;
        init_addr=partition(command_pid)+counter[7:0];
        case(phase)
            BOOT_REG: begin rf_addr=counter[6:0]; rf_we=1; rf_wdata=counter[4:0]==29 ? 32'd63 : 0; end
            BOOT_RAM: begin ram_addr=counter[9:0]; ram_we=1; ram_wdata=0; end
            RO_WAIT, RO_GET: rf_addr={pid,ir[9:5]};
            SP_WAIT, SP_GET: rf_addr={pid,5'd29};
            ARG_WAIT, ARG_GET: rf_addr={pid,5'd1};
            EVENT_WAIT, EVENT_GET: rf_addr={selected,event_index ? 5'd3 : 5'd2};
            EVENT_A1_WAIT, EVENT_A1_GET: ram_addr={8'd0,selected};
            STATUS_WAIT, STATUS_APPEND: ram_addr=10'd4+selected;
            TERM_STORE: begin ram_addr=10'd4+pid; ram_we=1; ram_wdata=fault; end
            START_CLEAR: begin ram_addr=10'd4+command_pid; ram_we=1; ram_wdata=0; end
            COMMIT: begin
                rf_addr={pid,ir[19:15]};
                rf_we=reg_write && (ir[19:15]!=29 || result<=63); rf_wdata=result;
                ram_we=mem_write;
            end
            SERVICE: begin
                if (!legacy_io && (service_id==0 || service_id==2)) begin
                    rf_addr={pid,5'd0}; rf_we=1;
                    rf_wdata=service_id==2 ? {30'd0,pid} : 0;
                end
                // Kernel-owned reserved RAM holds one immutable argument per PID.
                if(service_id>=3 && service_id<=10) begin
                    ram_addr={8'd0,pid}; ram_we=1; ram_wdata=arg1;
                end
            end
            REG_WAIT,REG_GET: rf_addr={command_pid,request_data[12:8]};
            MEM_WAIT,MEM_GET: ram_addr=partition(command_pid)+command_addr+word_index;
            MEM_WRITE: begin
                ram_addr=partition(command_pid)+command_addr+word_index;
                ram_we=1; ram_wdata=request_data[63:32];
            end
            START_REG: begin
                rf_addr={command_pid,counter[4:0]}; rf_we=1;
                rf_wdata=counter==29 ? 32'd63 : 0;
            end
            START_COPY: begin
                ram_addr=partition(command_pid)+counter[7:0]; ram_we=1; ram_wdata=initial_data;
            end
            CMD: if (request_op==6 && request_len==6 && request_data[7:0]<4 &&
                task_state[request_data[1:0]]==BLOCKED && token[request_data[1:0]]==request_data[15:8]) begin
                rf_addr={request_data[1:0],return_rd[request_data[1:0]]};
                rf_we=return_we[request_data[1:0]]; rf_wdata=request_data[16+:32];
            end
            default: begin end
        endcase
    end

    task error_reply;
        input [31:0] errno;
        begin rsp_error<=1; rsp_length<=4; rsp_payload<={352'd0,errno}; phase<=REPLY; end
    endtask
    task terminate_fault;
        input [31:0] errno;
        begin
            task_state[pid]<=TERMINATED; fault<=errno;
            trace_valid<=1; trace_pid<=pid; trace_pc<=instruction_pc;
            trace_instruction<=ir; trace_task_state<=TERMINATED;
            trace_flags<=task_flags[pid]; trace_reg_we<=0; trace_mem_we<=0;
            phase<=TERM_STORE;
        end
    endtask
    always @(posedge clock) begin
        trace_valid<=0;
        if (reset) begin
            phase<=BOOT_REG; counter<=0; pid<=3; selected<=0; event_cursor<=0;
            rsp_valid<=0; rsp_error<=0; rsp_length<=0; rsp_payload<=0; console_value<=0;
            ir<=0; instruction_pc<=0; a<=0; b<=0; result<=0; next_pc<=0;
            execute_condition<=0; reg_write<=0; mem_write<=0; link_write<=0; flags_write<=0;
            physical_addr<=0; service_id<=0; arg1<=0; event_index<=0;
            legacy_io<=0; legacy_output<=0; request_op<=0; request_len<=0; request_data<=0;
            command_pid<=0; command_addr<=0; word_count<=0; word_index<=0; search_count<=0; fault<=0;
            trace_pid<=0; trace_pc<=0; trace_instruction<=0; trace_reg_we<=0; trace_rd<=0;
            trace_reg_data<=0; trace_flags<=0; trace_mem_we<=0; trace_mem_addr<=0;
            trace_mem_data<=0; trace_task_state<=UNUSED;
            for(i=0;i<4;i=i+1) begin
                task_state[i]<=UNUSED; task_pc[i]<=0; task_link[i]<=0; task_flags[i]<=0;
                token[i]<=0; pending_service[i]<=0;
                at_end[i]<=0;
                pending_legacy[i]<=0;
                return_rd[i]<=0; return_we[i]<=0;
            end
        end else begin
            if (rsp_valid && rsp_ready) rsp_valid<=0;
            case(phase)
                BOOT_REG: if(counter==127) begin counter<=0; phase<=BOOT_RAM; end else counter<=counter+1'b1;
                BOOT_RAM: if(counter==1023) phase<=BOUNDARY; else counter<=counter+1'b1;
                BOUNDARY: if(cmd_valid && cmd_ready) begin
                    request_op<=cmd_opcode; request_len<=cmd_length; request_data<=cmd_payload[351:0];
                    command_pid<=cmd_payload[1:0]; rsp_error<=0; rsp_payload<=0; phase<=CMD;
                end else if(task_state[pid]==RUNNING) begin
                    instruction_pc<=task_pc[pid]; ir<=0;
                    if(task_pc[pid]>code_length ||
                        (task_pc[pid]==code_length && !at_end[pid]) ||
                        (task_pc[pid]<code_length && code_address>=4096) || code_base+code_length>4096) begin
                        instruction_pc<=task_pc[pid]; fault<=-32'd14; phase<=SP_WAIT;
                    end else begin fault<=0; phase<=SP_WAIT; end
                end else begin selected<=pid+1'b1; search_count<=0; phase<=SELECT; end
                FETCH: if(fault!=0) terminate_fault(fault);
                    else if(task_pc[pid]==code_length && at_end[pid]) terminate_fault(0);
                    else phase<=FETCH_WAIT;
                SP_WAIT: phase<=SP_GET;
                SP_GET: if(rf_rdata>63) terminate_fault(-32'd14); else phase<=FETCH;
                FETCH_WAIT: begin ir<=rom_data; phase<=DECODE; end
                DECODE: if(!valid_instruction) terminate_fault(-32'd22);
                    else begin execute_condition<=condition(ir[31:28],task_flags[pid]); phase<=RH_WAIT; end
                RH_WAIT: phase<=RH_GET;
                RH_GET: begin a<=rf_rdata; phase<=RO_WAIT; end
                RO_WAIT: phase<=RO_GET;
                RO_GET: begin b<=rf_rdata; phase<=EXEC; end
                EXEC: begin
                    result<=0; next_pc<=task_pc[pid]+1'b1;
                    reg_write<=0; mem_write<=0; link_write<=0; flags_write<=0;
                    legacy_io<=0; legacy_output<=0;
                    if(!execute_condition) phase<=COMMIT;
                    else if(kind==2 || (kind==0 && (operation==9 || operation==10))) begin
                        service_id<=kind==2 ? ir[9:0] : operation==9 ? 10'd3 : 10'd4;
                        legacy_io<=kind==0; legacy_output<=kind==0 && operation==10;
                        arg1<=operation==10 && kind==0 ? op2 : 0;
                        phase<=kind==2 ? ARG_WAIT : SERVICE;
                    end else if(kind==1) begin
                        if(b>=224) terminate_fault(-32'd14);
                        else begin physical_addr<=partition(pid)+b[7:0]; flags_write<=ir[24];
                            if(operation==0) begin mem_write<=1; phase<=COMMIT; end
                            else begin reg_write<=1; phase<=LOAD_WAIT; end
                        end
                    end else if(kind==3) begin
                        if((ir[22] ? task_link[pid] : ir[25] ? task_pc[pid]+op2 : op2)>=code_length)
                            terminate_fault(-32'd14);
                        else begin
                            next_pc<=ir[22] ? task_link[pid] : ir[25] ? task_pc[pid]+op2 : op2;
                            link_write<=ir[23]; flags_write<=ir[24]; result<=op2; phase<=COMMIT;
                        end
                    end else begin
                        reg_write<=1; flags_write<=ir[24]; phase<=COMMIT;
                        case(operation)
                            0:result<=a+op2; 1:result<=a-op2; 2:result<=a*op2;
                            3:if(op2==0) terminate_fault(-32'd33); else phase<=DIV_WAIT;
                            4:result<=a&op2; 5:result<=a|op2; 6:result<=a^op2;
                            7:result<=-a; 8:result<=op2; default:result<=0;
                        endcase
                    end
                end
                DIV_WAIT: if(divider_done) begin result<=quotient; phase<=COMMIT; end
                LOAD_WAIT: phase<=LOAD_GET;
                LOAD_GET: begin result<=ram_rdata; phase<=COMMIT; end
                COMMIT: if(reg_write && ir[19:15]==29 && result>63) terminate_fault(-32'd14); else begin
                    task_pc[pid]<=next_pc;
                    at_end[pid]<=(!execute_condition || kind!=3) && next_pc==code_length;
                    if(link_write) task_link[pid]<=instruction_pc+1'b1;
                    if(flags_write) task_flags[pid]<=kind==1 ? {a[31],a==0} : {result[31],result==0};
                    trace_valid<=1; trace_pid<=pid; trace_pc<=instruction_pc; trace_instruction<=ir;
                    trace_reg_we<=reg_write; trace_rd<=ir[19:15]; trace_reg_data<=result;
                    trace_flags<=flags_write ? (kind==1 ? {a[31],a==0} : {result[31],result==0}) : task_flags[pid];
                    trace_mem_we<=mem_write; trace_mem_addr<=physical_addr; trace_mem_data<=a;
                    trace_task_state<=RUNNING; phase<=BOUNDARY;
                    if((!execute_condition || kind!=3) && next_pc==code_length) begin
                        task_state[pid]<=TERMINATED; fault<=0; trace_task_state<=TERMINATED;
                        phase<=TERM_STORE;
                    end
                end
                ARG_WAIT: phase<=ARG_GET;
                ARG_GET: begin
                    arg1<=rf_rdata; phase<=SERVICE;
                end
                SERVICE: begin
                    task_pc[pid]<=task_pc[pid]+1'b1;
                    at_end[pid]<=task_pc[pid]+1'b1==code_length;
                    trace_valid<=1; trace_pid<=pid; trace_pc<=instruction_pc; trace_instruction<=ir;
                    trace_flags<=task_flags[pid]; trace_mem_we<=0; trace_reg_we<=rf_we;
                    trace_rd<=0; trace_reg_data<=rf_wdata;
                    if(service_id>10) terminate_fault(-32'd38);
                    else if(service_id==1 && !legacy_io) begin
                        task_state[pid]<=TERMINATED; fault<=arg1; trace_task_state<=TERMINATED;
                        phase<=TERM_STORE;
                    end else if(service_id==0) begin
                        task_state[pid]<=READY; trace_task_state<=READY;
                        selected<=pid+1'b1; search_count<=0; phase<=SELECT;
                    end else if(service_id==2) begin trace_task_state<=RUNNING; phase<=BOUNDARY; end
                    else begin
                        task_state[pid]<=BLOCKED; token[pid]<=token[pid]+1'b1;
                        pending_service[pid]<=service_id;
                        pending_legacy[pid]<=legacy_io;
                        return_rd[pid]<=legacy_io ? ir[19:15] : 0;
                        return_we[pid]<=!legacy_output;
                        if(service_id==4) console_value<=arg1;
                        trace_task_state<=BLOCKED; selected<=pid+1'b1; search_count<=0; phase<=SELECT;
                    end
                    if((service_id==0 || service_id==2) && task_pc[pid]+1'b1==code_length) begin
                        task_state[pid]<=TERMINATED; fault<=0; trace_task_state<=TERMINATED;
                        phase<=TERM_STORE;
                    end
                end
                SELECT: if(task_state[selected]==READY) begin
                    pid<=selected; task_state[selected]<=RUNNING; phase<=BOUNDARY;
                end else if(search_count==3) phase<=BOUNDARY;
                else begin selected<=selected+1'b1; search_count<=search_count+1'b1; end
                CMD: begin
                    case(request_op)
                        1: if(request_len!=0) error_reply(-32'd22); else begin
                            rsp_length<=36; selected<=3; phase<=STATUS_WAIT;
                        end
                        2: if(request_len!=1 || request_data[7:0]>=4) error_reply(-32'd22);
                            else if(task_state[command_pid]!=UNUSED && task_state[command_pid]!=TERMINATED) error_reply(-32'd16);
                            else if(length(command_pid)==0) error_reply(-32'd22);
                            else if(base(command_pid)+length(command_pid)>4096) error_reply(-32'd14);
                            else begin
                                counter<=0; token[command_pid]<=token[command_pid]+1'b1;
                                task_pc[command_pid]<=0; task_link[command_pid]<=0; task_flags[command_pid]<=0;
                                at_end[command_pid]<=0;
                                pending_service[command_pid]<=0; phase<=START_CLEAR;
                            end
                        3: if(request_len!=2 || request_data[7:0]>=4 || request_data[15:8]>34) error_reply(-32'd22);
                            else begin rsp_length<=4;
                                case(request_data[15:8])
                                    32:begin rsp_payload[31:0]<=task_pc[command_pid]; phase<=REPLY; end
                                    33:begin rsp_payload[31:0]<=task_link[command_pid]; phase<=REPLY; end
                                    34:begin rsp_payload[31:0]<={30'd0,task_flags[command_pid]}; phase<=REPLY; end
                                    default:phase<=REG_WAIT;
                                endcase
                            end
                        4,5: if(request_len<4 || request_data[7:0]>=4 || request_data[31:24]==0 ||
                                request_data[31:24]>10 ||
                                (request_op==4 && request_len!=4) ||
                                (request_op==5 && request_len!=4+request_data[31:24]*4)) error_reply(-32'd22);
                            else if(request_data[23:8]>=224 ||
                                {1'b0,request_data[23:8]}+request_data[31:24]>224) error_reply(-32'd14);
                            else if(request_op==5 && task_state[command_pid]!=BLOCKED &&
                                task_state[command_pid]!=UNUSED && task_state[command_pid]!=TERMINATED) error_reply(-32'd16);
                            else begin
                                command_addr<=request_data[17:8]; word_count<=request_data[27:24];
                                word_index<=request_op==4 ? request_data[27:24]-1'b1 : 0;
                                rsp_length<=request_op==4 ? request_data[31:24]*4 : 4;
                                phase<=request_op==4 ? MEM_WAIT : MEM_WRITE;
                            end
                        6: if(request_len!=6 || request_data[7:0]>=4) error_reply(-32'd22);
                            else if(task_state[command_pid]!=BLOCKED || token[command_pid]!=request_data[15:8]) error_reply(-32'd22);
                            else begin task_state[command_pid]<=READY; pending_service[command_pid]<=0;
                                rsp_length<=4; phase<=REPLY;
                            end
                        7: if(request_len!=0) error_reply(-32'd22);
                            else begin
                                // Four entries, rotated after each successful query; no event is consumed here.
                                if(task_state[event_cursor]==BLOCKED) selected<=event_cursor;
                                else if(task_state[(event_cursor+1)&3]==BLOCKED) selected<=event_cursor+1'b1;
                                else if(task_state[(event_cursor+2)&3]==BLOCKED) selected<=event_cursor+2'd2;
                                else if(task_state[(event_cursor+3)&3]==BLOCKED) selected<=event_cursor+2'd3;
                                else selected<=event_cursor;
                                phase<=REG_GET;
                            end
                        default:error_reply(-32'd22);
                    endcase
                end
                REG_WAIT: phase<=REG_GET;
                REG_GET: if(request_op==7) begin
                    if(task_state[selected]==BLOCKED) begin
                        rsp_length<=16; rsp_payload[7:0]<={6'd0,selected}; rsp_payload[15:8]<=token[selected];
                        rsp_payload[31:16]<={6'd0,pending_service[selected]};
                        event_cursor<=selected+1'b1;
                        // Blocked contexts cannot change until COMPLETE. Read r2/r3
                        // through the existing single-port bank instead of copying them.
                        event_index<=0; phase<=EVENT_A1_WAIT;
                    end else rsp_length<=0;
                    if(task_state[selected]!=BLOCKED) phase<=REPLY;
                end else begin rsp_payload[31:0]<=rf_rdata; phase<=REPLY; end
                EVENT_A1_WAIT: phase<=EVENT_A1_GET;
                EVENT_A1_GET: begin
                    rsp_payload[63:32]<=ram_rdata;
                    phase<=pending_legacy[selected] ? REPLY : EVENT_WAIT;
                end
                STATUS_WAIT: phase<=STATUS_APPEND;
                STATUS_APPEND: begin
                    rsp_payload<={64'd0,rsp_payload[247:0],ram_rdata,
                        19'd0,task_pc[selected],5'd0,task_state[selected]};
                    if(selected==0) phase<=REPLY;
                    else begin selected<=selected-1'b1; phase<=STATUS_WAIT; end
                end
                EVENT_WAIT: phase<=EVENT_GET;
                EVENT_GET: begin
                    if(event_index) begin rsp_payload[127:96]<=rf_rdata; phase<=REPLY; end
                    else begin rsp_payload[95:64]<=rf_rdata; event_index<=1; phase<=EVENT_WAIT; end
                end
                MEM_WAIT: phase<=MEM_GET;
                MEM_GET: begin
                    // Descending reads assemble little-endian words with a fixed shift.
                    rsp_payload<={64'd0,rsp_payload[287:0],ram_rdata};
                    if(word_index==0) phase<=REPLY;
                    else begin word_index<=word_index-1'b1; phase<=MEM_WAIT; end
                end
                MEM_WRITE: begin
                    request_data<={32'd0,request_data[351:32]};
                    if(word_index+1==word_count) phase<=REPLY; else word_index<=word_index+1'b1;
                end
                TERM_STORE: begin selected<=pid+1'b1; search_count<=0; phase<=SELECT; end
                START_CLEAR: phase<=START_REG;
                START_REG: if(counter==31) begin counter<=0; phase<=START_READ; end else counter<=counter+1'b1;
                START_READ: phase<=START_WAIT;
                START_WAIT: phase<=START_COPY;
                START_COPY: if(counter==223) begin task_state[command_pid]<=READY; rsp_length<=4; phase<=REPLY; end
                    else begin counter<=counter+1'b1; phase<=START_READ; end
                REPLY: if(!rsp_valid) begin rsp_valid<=1; phase<=BOUNDARY; end
                default:phase<=BOOT_REG;
            endcase
        end
    end
endmodule
