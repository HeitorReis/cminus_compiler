`timescale 1ns/1ps
`include "microos_test_config.vh"
module microos_core_tb;
    reg clock=0, reset=1, cmd_valid=0, rsp_ready=1;
    reg [7:0] cmd_opcode=0, cmd_length=0;
    reg [383:0] cmd_payload=0;
    wire cmd_ready, rsp_valid, rsp_error;
    wire [7:0] rsp_length;
    wire [383:0] rsp_payload;
    wire [31:0] console_value;
    wire trace_valid, trace_reg_we, trace_mem_we;
    wire [1:0] trace_pid, trace_flags;
    wire [31:0] trace_pc, trace_instruction, trace_reg_data, trace_mem_data;
    wire [4:0] trace_rd;
    wire [9:0] trace_mem_addr;
    wire [2:0] trace_task_state;
    microos_core #(.ROM_HEX(`TEST_ROM), .DATA_HEX(`TEST_RAM),
        .BASE0(`BASE0), .BASE1(`BASE1), .BASE2(`BASE2), .BASE3(`BASE3),
        .LENGTH0(`LENGTH0), .LENGTH1(`LENGTH1), .LENGTH2(`LENGTH2), .LENGTH3(`LENGTH3)) dut(.*);
    always #10 clock=~clock;
    integer log_file, j, k, rounds, service, event_pid, event_token;
    integer output_count[0:3], input_count, checks=0;
    reg [383:0] response, payload;
    reg error;
    reg [7:0] response_length;
    reg [31:0] r1, r2, r3, status_pc[0:3], status_exit[0:3];
    reg [7:0] states[0:3];
    reg finished, record_trace=1;
    always @(posedge clock) if(trace_valid && record_trace) begin
        if($isunknown({trace_pid,trace_pc,trace_instruction,trace_flags})) $fatal(1,"unknown architectural trace");
        $fdisplay(log_file,"TRACE %0d %08x %08x %0d %0d %08x %0d %0d %0d %08x %0d",
            trace_pid,trace_pc,trace_instruction,trace_reg_we,trace_rd,trace_reg_data,
            trace_flags,trace_mem_we,trace_mem_addr,trace_mem_data,trace_task_state);
    end
    task transact;
        input [7:0] opcode, size; input [383:0] data;
        integer timeout;
        reg [383:0] held_payload;
        reg [7:0] held_length;
        reg held_error;
        begin
            @(negedge clock); rsp_ready=0; cmd_valid=1; cmd_opcode=opcode; cmd_length=size; cmd_payload=data;
            timeout=0;
            while(!cmd_ready && timeout<10000) begin @(negedge clock); timeout=timeout+1; end
            if(timeout==10000) $fatal(1,"command timeout opcode=%0d phase=%0d",opcode,dut.phase);
            @(posedge clock); @(negedge clock); cmd_valid=0;
            timeout=0;
            while(!rsp_valid && timeout<10000) begin @(negedge clock); timeout=timeout+1; end
            if(timeout==10000) $fatal(1,"response timeout");
            held_payload=rsp_payload; held_length=rsp_length; held_error=rsp_error;
            if(checks<10 || opcode==6) repeat(64) begin
                @(negedge clock);
                if(!rsp_valid || rsp_payload!==held_payload || rsp_length!==held_length || rsp_error!==held_error)
                    $fatal(1,"response changed under bridge backpressure");
            end
            response=rsp_payload; error=rsp_error; response_length=rsp_length;
            if($isunknown({response,error,response_length})) $fatal(1,"unknown command response");
            rsp_ready=1; @(posedge clock); @(negedge clock);
            checks=checks+1;
        end
    endtask
    task expect_errno;
        input [31:0] value;
        begin if(!error || response_length!=4 || response[31:0]!==value)
            $fatal(1,"errno expected %0d received error=%0d value=%0d",$signed(value),error,$signed(response[31:0])); end
    endtask
    task get_status;
        begin
            transact(1,0,0);
            if(error || response_length!=36) $fatal(1,"bad STATUS");
            for(j=0;j<4;j=j+1) begin
                states[j]=response[j*72+:8]; status_pc[j]=response[j*72+8+:32]; status_exit[j]=response[j*72+40+:32];
            end
        end
    endtask
    task complete_event;
        input [31:0] value;
        begin
            payload=0; payload[7:0]=event_pid; payload[15:8]=event_token; payload[47:16]=value;
            transact(6,6,payload);
            if(error || response[31:0]!=0) $fatal(1,"valid completion rejected");
        end
    endtask
    task dump_context;
        begin
            get_status;
            for(k=0;k<4;k=k+1) begin
                $fdisplay(log_file,"STATUS %0d %0d %08x %08x",k,states[k],status_pc[k],status_exit[k]);
                for(j=0;j<35;j=j+1) begin
                    payload=0; payload[7:0]=k; payload[15:8]=j;
                    transact(3,2,payload);
                    if(error) $fatal(1,"REG_READ failed");
                    $fdisplay(log_file,"REG %0d %0d %08x",k,j,response[31:0]);
                end
                for(j=0;j<224;j=j+1) begin
                    payload=0; payload[7:0]=k; payload[23:8]=j; payload[31:24]=1;
                    transact(4,4,payload);
                    if(error) $fatal(1,"MEM_READ failed");
                    $fdisplay(log_file,"MEM %0d %0d %08x",k,j,response[31:0]);
                end
            end
        end
    endtask
    initial begin
        log_file=$fopen(`TEST_LOG,"w");
        if(!log_file) $fatal(1,"cannot open trace log");
        input_count=0;
        for(j=0;j<4;j=j+1) output_count[j]=0;
        repeat(4) @(negedge clock); reset=0;
        get_status;
        for(j=0;j<4;j=j+1) if(states[j]!=0) $fatal(1,"boot must not autostart");
        // Reject malformed commands and ranges before any memory mutation.
        transact(2,1,384'd4); expect_errno(-32'd22);
        payload=0; payload[31:24]=2; payload[23:8]=223;
        transact(4,4,payload); expect_errno(-32'd14);
        payload[63:32]=32'hdeadbeef;
        transact(5,12,payload); expect_errno(-32'd14);
        payload=0; payload[31:24]=1; payload[23:8]=223;
        transact(4,4,payload);
        if(error || response[31:0]!=0) $fatal(1,"invalid write partially mutated RAM");
        transact(6,6,0); expect_errno(-32'd22);
        for(k=0;k<4;k=k+1) begin
            payload=0; payload[7:0]=k; transact(2,1,payload);
            if(error) $fatal(1,"START rejected PID=%0d",k);
        end
        // Replay side effects belongs to the separate frame bridge, not this core port.
        finished=0; rounds=0;
        while(!finished && rounds<3000) begin
            transact(7,0,0);
            if(error) $fatal(1,"EVENT query failed");
            if(response_length==16) begin
                event_pid=response[7:0]; event_token=response[15:8]; service=response[31:16];
                r1=response[63:32]; r2=response[95:64]; r3=response[127:96];
                $fdisplay(log_file,"EVENT %0d %0d %0d %08x %08x %08x",event_pid,event_token,service,r1,r2,r3);
                // START must not clear a blocked context or its pending generation.
                payload=0; payload[7:0]=event_pid; transact(2,1,payload); expect_errno(-32'd16);
                payload=0; payload[7:0]=event_pid; payload[15:8]=event_token+1;
                transact(6,6,payload); expect_errno(-32'd22);
                case(service)
                    3:begin complete_event(-32'd17); input_count=input_count+1; end
                    4:begin output_count[event_pid]=output_count[event_pid]+1; complete_event(0); end
                    5:complete_event(2);
                    6:begin
                        payload=0; payload[7:0]=event_pid; payload[23:8]=r2; payload[31:24]=3;
                        payload[63:32]=65; payload[95:64]=66; payload[127:96]=10;
                        transact(5,16,payload);
                        if(error) $fatal(1,"blocked task read buffer mutation rejected");
                        complete_event(3);
                    end
                    7:begin
                        payload=0; payload[7:0]=event_pid; payload[23:8]=r2; payload[31:24]=3;
                        transact(4,4,payload);
                        if(error || response[95:0]!=={32'd10,32'd66,32'd65}) $fatal(1,"file write buffer differs");
                        complete_event(3);
                    end
                    8,9,10:complete_event(0);
                    default:$fatal(1,"unexpected external service %0d",service);
                endcase
                // A stale completion must never write a resumed task's registers.
                payload=0; payload[7:0]=event_pid; payload[15:8]=event_token;
                transact(6,6,payload); expect_errno(-32'd22);
            end else if(response_length!=0) $fatal(1,"bad EVENT length");
            get_status;
            finished=states[0]==4 && states[1]==4 && states[2]==4 && states[3]==4;
            rounds=rounds+1;
        end
        if(!finished) $fatal(1,"tasks did not terminate");
        dump_context;
        record_trace=0;
        // Reset while the diagnostic response is back-pressured must restart boot.
        rsp_ready=0; reset=1; repeat(4) @(negedge clock); reset=0; rsp_ready=1;
        get_status;
        for(j=0;j<4;j=j+1) if(states[j]!=0 || status_pc[j]!=0 || status_exit[j]!=0) $fatal(1,"reset did not clear task metadata");
        transact(3,2,384'd29<<8);
        if(error || response[31:0]!=63) $fatal(1,"reset SP mismatch");
        transact(3,2,384'd31<<8);
        if(error || response[31:0]!=0) $fatal(1,"reset FP mismatch");
        $fclose(log_file);
        $display("PASS: microOS core commands, completions and context dump (%0d checks)",checks);
        $finish;
    end
    initial begin #200000000; $fatal(1,"global test timeout"); end
endmodule
