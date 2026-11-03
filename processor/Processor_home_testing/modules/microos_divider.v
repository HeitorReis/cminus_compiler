module microos_divider(
    input clock, input reset, input start,
    input [31:0] dividend, divisor,
    output reg busy, output reg done, output reg [31:0] quotient
);
    reg [31:0] numerator, denominator, partial_quotient;
    reg [32:0] remainder;
    reg [5:0] count;
    reg negative;
    wire [32:0] shifted = {remainder[31:0], numerator[31]};
    wire subtract = shifted >= {1'b0, denominator};
    wire [31:0] next_quotient = {partial_quotient[30:0], subtract};
    always @(posedge clock) begin
        done <= 0;
        if (reset) begin
            busy <= 0; done <= 0; quotient <= 0;
            numerator <= 0; denominator <= 0; partial_quotient <= 0;
            remainder <= 0; count <= 0; negative <= 0;
        end else if (start && !busy) begin
            busy <= 1; count <= 0; remainder <= 0; partial_quotient <= 0;
            negative <= dividend[31] ^ divisor[31];
            numerator <= dividend[31] ? -dividend : dividend;
            denominator <= divisor[31] ? -divisor : divisor;
        end else if (busy) begin
            numerator <= {numerator[30:0], 1'b0};
            remainder <= subtract ? shifted - {1'b0, denominator} : shifted;
            partial_quotient <= next_quotient;
            count <= count + 1'b1;
            if (count == 31) begin
                quotient <= negative ? -next_quotient : next_quotient;
                busy <= 0; done <= 1;
            end
        end
    end
endmodule
