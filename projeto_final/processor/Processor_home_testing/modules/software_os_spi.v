// Faz a ponte SPI entre o Arduino e a CPU, guardando uma palavra de 32 bits por direção.
// ACK significa confirmação de recebimento; cada envio aguarda seu ACK antes do próximo.
// SCK é o clock enviado pelo Arduino; CS em 0 seleciona a FPGA para a troca de dados.
// MOSI leva dados do Arduino à FPGA; MISO leva a resposta da FPGA ao Arduino.
// Estados usam clock de 50 MHz; reset síncrono em nível alto.
// SPI: modo 0, bit mais significativo primeiro, 125 kHz; o Arduino lê MISO na subida de SCK.
// CS deve selecionar a FPGA ao menos quatro ciclos internos antes do primeiro pulso
// e continuar selecionando por quatro ciclos após o último. Cada meio período de SCK também exige quatro ciclos.
// Quadro de 8 bytes: assinatura 0xA5 0x5A, flags, 4 bytes de dados e 1 byte reservado.
// Os bytes de dados vão do menos ao mais significativo; cada byte começa pelo bit mais significativo.
// Flags: bit 0 indica dados válidos, bit 1 confirma a sequência recebida, bit 2 identifica o envio.
// A FPGA só confirma uma palavra do Arduino quando consegue guardá-la para a CPU.
module software_os_spi(
    input clock, input reset,
    input spi_sck, input spi_mosi, input spi_cs_n,
    output reg spi_miso, output spi_miso_oe,
    output reg rx_valid, output reg [31:0] rx_data, input rx_ready,
    input tx_valid, input [31:0] tx_data, output tx_ready
);
    // SCK, MOSI e CS passam por duas etapas para serem lidos no clock interno da FPGA.
    reg [1:0] sck_sync;
    reg [1:0] mosi_sync;
    reg [1:0] cs_sync;
    reg sck_previous;
    reg cs_previous;
    wire sck_rise = sck_sync[1] && !sck_previous; // SCK mudou de 0 para 1: lê um bit do Arduino.
    wire sck_fall = !sck_sync[1] && sck_previous; // SCK mudou de 1 para 0: prepara o próximo bit da resposta.

    reg last_rx_seq; // Sequência (0 ou 1) da última palavra aceita; evita receber a mesma palavra duas vezes.
    reg own_seq; // Alterna entre 0 e 1 a cada novo envio para identificar qual palavra foi confirmada.
    reg tx_pending; // 1 mantém a palavra disponível até o Arduino confirmar o recebimento; 0 permite novo envio.
    reg [31:0] tx_word; // Palavra da CPU preservada até o Arduino confirmar o recebimento.
    reg [63:0] tx_shift; // Quadro de resposta que sai por MISO, um bit por vez.
    reg [63:0] rx_shift; // Quadro do Arduino montado com os bits recebidos por MOSI.
    reg [6:0] bit_count;
    reg frame_pending; // 1 indica que este quadro anunciou uma palavra ao Arduino e pode receber seu ACK.

    wire [31:0] outgoing_word = tx_pending ? tx_word : 32'd0;
    wire [55:0] outgoing_body = {8'ha5, 8'h5a,
        5'b0, own_seq, last_rx_seq, tx_pending,
        outgoing_word[7:0], outgoing_word[15:8],
        outgoing_word[23:16], outgoing_word[31:24]};
    wire [63:0] prepared_frame = {outgoing_body, 8'h00}; // Último byte: opções reservadas para adições futuras.
    wire frame_good = bit_count == 7'd64 && rx_shift[63:48] == 16'ha55a && // Exige 64 bits e a assinatura inicial 0xA5 0x5A.
        rx_shift[47:43] == 0; // Os bits 3..7 das flags devem ser zero.

    assign tx_ready = !reset && !tx_pending;
    // Com CS em 1, o módulo de topo põe MISO em alta impedância: a FPGA deixa de dirigir o pino.
    // Usa o CS direto do pino para liberar MISO sem o atraso das duas etapas de sincronização.
    assign spi_miso_oe = !spi_cs_n;

    always @(posedge clock) begin
        if (reset) begin
            sck_sync <= 0; mosi_sync <= 0; cs_sync <= 2'b11;
            sck_previous <= 0; cs_previous <= 1;
            last_rx_seq <= 0; own_seq <= 0; tx_pending <= 0;
            tx_word <= 0; rx_valid <= 0; rx_data <= 0;
            tx_shift <= 0; rx_shift <= 0; bit_count <= 0;
            frame_pending <= 0;
            // 0xA5 (10100101 em binário) é o primeiro byte do cabeçalho da resposta SPI.
            // Prepara seu primeiro bit (1) na saída MISO antes de CS selecionar a FPGA,
            // para o Arduino ler o valor correto no primeiro pulso de clock.
            spi_miso <= 1;
        end else begin
            sck_sync <= {sck_sync[0], spi_sck};
            mosi_sync <= {mosi_sync[0], spi_mosi};
            cs_sync <= {cs_sync[0], spi_cs_n};
            sck_previous <= sck_sync[1];
            cs_previous <= cs_sync[1];

            if (rx_valid && rx_ready) rx_valid <= 0;
            if (tx_valid && tx_ready) begin
                tx_word <= tx_data;
                own_seq <= !own_seq;
                tx_pending <= 1;
            end

            if (cs_previous && !cs_sync[1]) begin
                tx_shift <= prepared_frame;
                spi_miso <= prepared_frame[63];
                frame_pending <= tx_pending;
                rx_shift <= 0;
                bit_count <= 0;
            end else if (!cs_previous && cs_sync[1]) begin
                if (frame_good) begin
                    // O ACK só vale para a palavra presente quando o Arduino selecionou a FPGA.
                    // Uma palavra da CPU recebida depois desse instante ainda precisa ser enviada.
                    if (frame_pending && tx_pending && rx_shift[41] == own_seq) // Bit 1 das flags: ACK da sequência enviada.
                        tx_pending <= 0;
                    if (rx_shift[40] && rx_shift[42] != last_rx_seq && // Bits 0 e 2 das flags: palavra válida e sequência nova.
                        (!rx_valid || rx_ready)) begin
                        rx_data <= {rx_shift[15:8], rx_shift[23:16],
                                    rx_shift[31:24], rx_shift[39:32]};
                        rx_valid <= 1;
                        last_rx_seq <= rx_shift[42];
                    end
                end
                spi_miso <= 1;
            end else if (!cs_sync[1]) begin
                if (sck_rise) begin
                    // Para em 65 bits (64 + 1) para manter inválidos os quadros longos demais.
                    if (bit_count < 7'd65) bit_count <= bit_count + 1'b1;
                    if (bit_count < 7'd64)
                        rx_shift <= {rx_shift[62:0], mosi_sync[1]};
                end
                if (sck_fall) begin
                    tx_shift <= {tx_shift[62:0], 1'b0};
                    spi_miso <= tx_shift[62];
                end
            end else begin
                spi_miso <= 1;
            end
        end
    end
endmodule
