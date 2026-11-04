# Montagem elétrica

Perfil atual: PreemptOS_EP4CE10, Uno preempt_os_io. Pinagem completa no QSF; sequência no README.

### 3.2. Conversores: nao conectar 5 V direto

Ainda nao foi identificado um conversor entre os materiais do usuario. Antes
de montar, obter seu modelo, esquema, orientacao e pinos de alimentacao,
habilitacao e canais. Nao aplicar pinagem generica HV/LV a um modulo desconhecido.
O modulo/regulador de alimentacao visto na foto nao substitui essa conversao.

Requisitos a verificar no conversor e na montagem, nao apenas no anuncio:

| Canal necessario | Entrada | Saida | Comportamento esperado |
|---|---|---|---|
| CS | D10, 5 V | FPGA SPI_CS_N, 3,3 V | Direcional; CS alto durante inicializacao |
| MOSI | D11, 5 V | FPGA SPI_MOSI, 3,3 V | Push-pull, sem inverter |
| SCK | D13, 5 V | FPGA SPI_SCK, 3,3 V | Push-pull, modo 0 a 125 kHz |
| MISO | FPGA SPI_MISO, 3,3 V | D12, nivel 5 V | Sentido inverso; saida liberada com CS alto |

Conferir limites de tensao e transicao, atraso/carga dos cabos, estado de OE,
desacoplamento e entradas nao usadas. O buffer de MISO deve liberar a saida
com CS alto; VIRTUAL_SPI=0 tambem libera a saida da FPGA. Se houver pino DIR,
verificar a direcao de cada grupo: tres canais vao e um volta, nao sao quatro
canais no mesmo sentido. Modulo bidirecional generico para I2C nao comprova
adequacao a SPI push-pull.

Tambem e obrigatorio definir a sequencia de energia: isolamento quando uma
alimentacao cai, tratamento de entradas/saidas sem VCC e origem de cada
pull-up. Desabilitar OE por si so nao corta um pull-up ligado ao GPIO. Uma
fonte externa de 3,3 V pode manter esse GPIO energizado com a FPGA desligada.
Nao deixar alimentacao parasita por sinais; nao ligar/desligar uma placa
isoladamente com fiacao ativa sem verificar essa condicao no circuito real.

SN74LVC125A a 3,3 V (ida, entradas tolerantes a 5 V) e SN74AHCT125 a 5 V
(retorno TTL) sao exemplos de familias para um projeto de conversao, **nao
uma receita pronta de protoboard**. Exigem circuito e sequenciamento proprios;
nao substituir por 74HC125 ou unir OEs a um jumper sem verificar os limites
eletricos. A ligacao por numeros de pino do conversor sera fechada somente
apos identificar e validar o componente/modulo realmente usado.

### 3.3. Alimentacao e cabos

Alimentar UNO e FPGA pelas entradas recomendadas de cada placa. Compartilhar
GND, nao unir saidas dos reguladores. Nao alimentar a FPGA pelo 3,3 V do UNO.
Confirmar tensoes antes de conectar os sinais; nunca aplicar GPIO 5 V direto
na FPGA. A EEPROM conserva dados sem energia, mas o modulo E/S precisa estar
alimentado para executar comandos.

Conferir continuidade de GND sem energia. Depois, com os fios de sinal ainda
desconectados, conferir as alimentacoes do conversor com multimetro segundo
seu esquema. Nao alimentar a FPGA ou seus pull-ups por uma fonte independente
sem revisar a sequencia de energia e a protecao contra alimentacao parasita.
No primeiro ensaio usar jumpers curtos (preferencialmente ate 15 cm como ponto
de partida de bancada, nao como limite eletrico certificado), sem fios soltos,
com GND acompanhando os sinais. Nao testar resistencia/continuidade energizado.
O multimetro verifica DC; pulsos e integridade SPI exigem analisador/osciloscopio.

Fontes primarias consultadas em 2026-10-16: [pinout UNO R3](https://docs.arduino.cc/resources/pinouts/A000066-full-pinout.pdf),
[SN74LVC125A](https://www.ti.com/lit/ds/symlink/sn74lvc125a.pdf) e
[SN74AHCT125](https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf).
Essas fontes confirmam UNO/CIs; nao confirmam os headers da RZ301.

