module software_os_hex_display(input clock, reset, input [15:0] number,
    output reg [3:0] digits, output reg [7:0] segments);
    reg [15:0] refresh_count;
    reg [3:0] nibble;
    always @(posedge clock)
        if (reset) refresh_count<=0;
        else refresh_count<=refresh_count+1'b1;
    always @* begin
        digits=~(4'b0001 << refresh_count[15:14]);
        case (refresh_count[15:14])
            0: nibble=number[3:0];
            1: nibble=number[7:4];
            2: nibble=number[11:8];
            3: nibble=number[15:12];
        endcase
        case (nibble)
            0: segments=8'hc0; 1: segments=8'hf9; 2: segments=8'ha4; 3: segments=8'hb0;
            4: segments=8'h99; 5: segments=8'h92; 6: segments=8'h82; 7: segments=8'hf8;
            8: segments=8'h80; 9: segments=8'h90; 10: segments=8'h88; 11: segments=8'h83;
            12: segments=8'hc6; 13: segments=8'ha1; 14: segments=8'h86; 15: segments=8'h8e;
        endcase
    end
endmodule
