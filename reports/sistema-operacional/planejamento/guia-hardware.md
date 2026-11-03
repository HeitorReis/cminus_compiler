# Hardware do SO: FPGA e UNO R3

Este e o ponto de entrada para a montagem do SO em C-minus na RZ301
EP4CE6E22C8. Usar
[SoftwareOS.qpf](../../../processor/Processor_home_testing/SoftwareOS.qpf),
o [kernel C-minus](../../../operating_system/target/kernel.cm) e o firmware
[software_os_io.ino](../../../operating_system/io_module/software_os_io/software_os_io.ino).
O PC funciona somente como terminal serial textual. O UNO oferece E/S e disco
de blocos em EEPROM; kernel, escalonamento e sistema de arquivos ficam na FPGA.

## Guias atuais

- [Implementacao e estado de validacao](../../../operating_system/target/README.md).
- [Uso e comandos](../../../operating_system/target/USAGE.md).
- [Montagem, reset coordenado e diagnostico](../../../operating_system/target/HARDWARE.md).

## Ligacoes logicas

| UNO R3 | Sinal FPGA | Sentido | Conversao obrigatoria | Header FPGA |
|---|---|---|---|---|
| D10 | `SPI_CS_N` (CS) | UNO -> FPGA | 5 para 3,3 V | P1 rotulo 11, superior coluna 3 |
| D11 | `SPI_MOSI` | UNO -> FPGA | 5 para 3,3 V | P1 rotulo 7, superior coluna 4 |
| D13 | `SPI_SCK` | UNO -> FPGA | 5 para 3,3 V | P1 rotulo 2, superior coluna 5 |
| D12 | `SPI_MISO` | FPGA -> UNO | Buffer de 3,3 para 5 V | P1 rotulo 3, inferior coluna 5 |
| GND | GND | Referencia comum | Sem conversao | P1 GND extremo direito |

Nunca aplicar 5 V diretamente a FPGA. Nao unir as linhas de 5 V das duas
placas nem as saidas de seus reguladores. Alimentar cada placa pela entrada
apropriada e compartilhar GND. O buffer de retorno MISO deve liberar a saida
quando CS estiver alto.

## Pendencias antes da montagem

Mapa definido nos closes de 2026-10-26, com USB/display acima e FPGA abaixo de
P1. Colunas contadas da esquerda incluindo5V/3V3; rotulos sao redes do FPGA,
nao indices de terminais. Deixar LCD/J4 sem conexao, pois compartilha essas
linhas. Conferir VCCIO/continuidade e conversor antes de aplicar sinais.

O [SoftwareOS.qsf](../../../processor/Processor_home_testing/SoftwareOS.qsf)
mantem os quatro sinais SPI como `VIRTUAL_PIN`. **Nao programar o SOF virtual.**
A foto confirma EP4CE10E22C8N, diferente do QSF EP4CE6. A revisao fisica
precisa usar EP4CE10E22C8, mapa P1, VIRTUAL_SPI=0 e nova validacao de fit/timing
e I/O externo, conforme `target/HARDWARE.md`.
Resultados de simulacao e fit virtual nao comprovam funcionamento em placa.

## Historico

O [guia anterior completo](guia-hardware-historico.md) preserva a arquitetura
com `MicroOS.qpf`, `microos_bridge` e provider de arquivos no PC. Seus comandos
e resultados pertencem ao prototipo anterior. A entrada paralela D2 a D5
tambem e legacy e nao corresponde ao perfil SPI atual.
