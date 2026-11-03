# SO em C-minus na FPGA

**Nova revisao preemptiva:** [dez programas no UNO, carga e execucao na FPGA](preempt/README.md).
Agora oferece `run all` interativo e `run auto` sem entradas, selecionados
a cada inicio, alem das versoes individuais. Catalogo20, ate dez usuarios ativos.
Ela usa `PreemptOS_EP4CE10.qpf` + `preempt_os_io.ino`, tem validacao de
modelo/RTL/fit e aguarda ensaio nas placas. O perfil cooperativo descrito
abaixo permanece separado para retorno; nao misturar firmware e SOF.

O perfil fisico atual compila o kernel C-minus para a OMDAZZ EP4CE10E22C8,
usando `processor/Processor_home_testing/SoftwareOS_Shell_EP4CE10.qpf`
para a shell textual ou `SoftwareOS_EP4CE10.qpf` para a demo numerica.
O baseline `SoftwareOS.qpf` EP4CE6 e virtual e nao serve para essa placa. O UNO R3 executa
`software_os_io.ino` como modulo de E/S e disco de blocos em EEPROM.
O PC funciona somente como terminal serial textual; kernel, escalonamento
e sistema de arquivos executam em C-minus na FPGA.

## Guias atuais

- [Comandos do perfil preemptivo: sintaxe,variacoes e limites](preempt/COMMANDS.md).
- [Roteiro para um artigo completo do projeto](../reports/sistema-operacional/debriefing/03-roteiro-artigo.md).
- [Shell C-minus: carregar e usar ls, cat, cp, rm e editor](target/SHELL.md).
- [Implementacao, compilacao e estado de validacao](target/README.md).
- [Uso e comandos](target/USAGE.md).
- [Continuar pelo WSL e preparar o Programmer EP4CE10](target/PASSO_A_PASSO_WSL.md).
- [Montagem FPGA-UNO e limites de bancada](target/HARDWARE.md).
- [Firmware e ligacoes do modulo UNO](io_module/README.md).

## Antes de montar

UNO D10 = CS, D11 = MOSI e D13 = SCK exigem conversao de 5 para 3,3 V.
D12 = MISO recebe o retorno da FPGA por buffer de 3,3 para 5 V.
Usar GND comum; nunca aplicar 5 V diretamente na FPGA nem unir as linhas
de 5 V das duas placas.

O [guia de hardware](target/HARDWARE.md) agora define P1 11/7/2/3 para
CS/MOSI/SCK/MISO, conforme os closes recebidos em 2026-10-26.
SoftwareOS.qsf continua EP4CE6/virtual; nao programar seu SOF. O novo
SoftwareOS_EP4CE10.qpf/qsf foi criado e compilado em 2026-11-02 com pinos
reais e MIFs do kernel. Conferir conversao/VCCIO e montagem antes do ensaio:
o fit passou, mas o cabo/SPI externo nao foi qualificado em placa.

## Historico

O [README anterior](README-historico.md) preserva o prototipo com kernel RTL,
provider no PC e seus comandos. Esse material nao e roteiro do perfil atual.
