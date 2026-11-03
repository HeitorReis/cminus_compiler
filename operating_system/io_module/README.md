# Modulo E/S do SO: Arduino UNO R3

**Nova versao preemptiva:** [preempt_os_io.ino](preempt_os_io/preempt_os_io.ino)
com `catalog.h` na mesma pasta, para `PreemptOS_EP4CE10.qpf`.
Roteiro completo em [preempt/README.md](../preempt/README.md). Oferece vinte
imagens nativas em PROGMEM, mantendo blocos EEPROM e texto. Nao interpreta
comandos nem escolhe processos. A versao abaixo permanece para o perfil
cooperativo; as duas versoes de protocolo nao devem ser misturadas.
O catalogo novo inclui dez versoes automaticas em C-minus (prefixo a) e
compartilha arrays identicos para caber na flash. Atualizar sketch e SOF
para selecionar `run auto`; o UNO nao fornece entradas artificiais.

O firmware atual e
[software_os_io.ino](software_os_io/software_os_io.ino).
O UNO faz E/S serial e oferece blocos persistentes em EEPROM; o kernel e o
sistema de arquivos ficam em C-minus na FPGA. O projeto FPGA e
[SoftwareOS_EP4CE10.qpf](../../processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf),
para o chip EP4CE10 da foto. O PC e somente terminal serial textual a115200baud.

O console mostra BOOT, INPUT e OUTPUT. Nao ha STATUS periodico: avisos SPI
aparecem apenas quando o estado de erro muda, com uma mensagem de recuperacao.
Para aplicar essa versao, reabrir o sketch atualizado e carregar no UNO;
nao e necessario recompilar a FPGA. Detalhes em [IO.md](../target/IO.md#terminal-usb).

## Guias atuais

- [Shell interpretada na FPGA: comandos e atualizacao das duas placas](../target/SHELL.md).
- [Implementacao e validacao](../target/README.md).
- [Uso e comandos](../target/USAGE.md).
- [Montagem e sequencia de bancada](../target/HARDWARE.md).

## Ligacao logica SPI

| UNO R3 | Sinal FPGA | Sentido | Conversao obrigatoria |
|---|---|---|---|
| D10 | `SPI_CS_N` (CS) | UNO -> FPGA | 5 para 3,3 V |
| D11 | `SPI_MOSI` | UNO -> FPGA | 5 para 3,3 V |
| D13 | `SPI_SCK` | UNO -> FPGA | 5 para 3,3 V |
| D12 | `SPI_MISO` | FPGA -> UNO | Buffer de 3,3 para 5 V |
| GND | GND | Referencia comum | Sem conversao |

Nunca conectar GPIO de 5 V diretamente a FPGA nem unir as linhas de 5 V
das placas. Alimentar cada placa pela entrada apropriada e compartilhar GND.
O buffer de MISO deve liberar a saida quando CS estiver alto.

Posicoes definidas em 2026-10-26 no [guia fio a fio](../target/HARDWARE.md):
P1 11/7/2/3 para CS/MOSI/SCK/MISO e GND na extrema direita. O chip fotografado
e EP4CE10E22C8N. Os quatro sinais SPI no baseline antigo
[SoftwareOS.qsf](../../processor/Processor_home_testing/SoftwareOS.qsf)
estao como `VIRTUAL_PIN`. Nao programar o SOF virtual; seguir o guia de
hardware para validar conversor/VCCIO antes da montagem. O novo projeto
SoftwareOS_EP4CE10 ja passou fit/timing interno com pinos reais; nao e teste
eletrico. Roteiro atual: [WSL/Quartus](../target/PASSO_A_PASSO_WSL.md).

## Historico

Para medir os divisores com FPGA desconectada existe o sketch temporario
[voltage_check](voltage_check/README.md). Nao e o firmware do SO: depois da
medicao restaurar software_os_io. Nao usa SPI nem grava EEPROM.

A entrada paralela 0..7 de `io_module.ino`, com D2 a D5, esta preservada no
[README historico](README-historico.md). Ela nao corresponde ao SPI do SO.
O firmware `microos_bridge` pertence ao prototipo anterior; para este perfil,
usar `software_os_io.ino`.
