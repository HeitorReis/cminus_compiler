# Guia de uso do SO C-minus

Para os comandos textuais novos, usar [SHELL.md](SHELL.md) e o projeto
SoftwareOS_Shell_EP4CE10. As instrucoes numericas abaixo preservam a demo
anterior com SoftwareOS_EP4CE10; nao misturar seus MIFs/SOFs.

Atualizado em 2026-11-02. Este e o roteiro do perfil **SoftwareOS**: o kernel,
escalonador e filesystem executam em C-minus na FPGA; o UNO R3 oferece E/S e
blocos EEPROM; o PC apenas envia linhas e mostra texto. Os comandos `ps`,
`run`, `send`, `ls` e `cat` do console Python antigo nao existem neste menu.

## 1. O que pode ser feito agora

Para continuar apos compilar no Ubuntu/WSL, usar o
[passo a passo WSL, Quartus e Programmer](PASSO_A_PASSO_WSL.md). O projeto
`SoftwareOS_EP4CE10.qpf` foi criado e compilado para o chip fotografado.
Nao e mais necessario montar essa revisao manualmente. A conferencia eletrica
e o ensaio FPGA-UNO continuam pendentes; fit nao valida fios/conversores.

| Ambiente | O que executar | O que comprova |
|---|---|---|
| PC, sem placas | Build e aceite abaixo | Kernel compilado executando em modelo de CPU |
| ModelSim/Quartus | Runners RTL/fit | Datapath, SPI e fit interno; nao a fiacao |
| UNO isolado | Compilar/carregar o sketch correto | Firmware instalado; nao o enlace completo |
| FPGA + UNO | Roteiro de bancada apos fechar a pinagem | Funcionamento fisico, ainda nao ensaiado |

**Atualizacao de 2026-10-26:** os terminais foram definidos em P1: 11/7/2/3
para CS/MOSI/SCK/MISO. O chip fotografado e EP4CE10E22C8N, diferente do EP4CE6
do QSF. A montagem depende de identificar o conversor e validar a revisao fisica.
O QSF baseline SoftwareOS ainda tem SPI virtual; a nova revisao
SoftwareOS_EP4CE10 tem pinos reais e gera seu proprio SOF de bancada.
Veja o [mapa fio a fio](HARDWARE.md#31-onde-cada-fio-vai)
e a [identificacao pela foto recebida](HARDWARE.md#34-o-que-a-foto-da-bancada-confirma).

## 2. Compilar o kernel e verificar sem placas

Abrir PowerShell na raiz `D:\LocalVSCodes\cminus_compiler`. Requisitos: Python
e distribuicao WSL Ubuntu com GCC, make, Flex e Bison. Para preparar o frontend,
executar no terminal Ubuntu, se essas dependencias ainda nao estiverem presentes:

```bash
sudo apt update
sudo apt install -y gcc make flex bison
```

No PowerShell, na raiz:

```powershell
python -B -m operating_system.target.build operating_system/target/kernel.cm
python -B -m operating_system.target.verify --report operating_system/target/build/acceptance.json
python -B -m unittest discover -s operating_system/target -v
```

O build produz `image.asm`, `rom.hex`, `rom.mif`, `ram.hex`, `ram.mif` e
`manifest.json` em `operating_system/target/build/`. Sao arquivos gerados:
alterar [kernel.cm](kernel.cm), nao editar as imagens para corrigir o SO.
Consultar o manifesto para conferir a imagem usada nos ensaios.

O aceite fornece entradas automaticamente a um periferico de bancada.
Nao abre a porta do UNO, nao usa o disco fisico e nao e o terminal interativo.
Os resultados reais ja obtidos estao em [VALIDATION.md](VALIDATION.md).

Com ModelSim e Quartus disponiveis:

```powershell
python -B tools/run_software_os_kernel.py
python -B tools/run_software_os_spi.py
python -B tools/run_software_os_rtl.py --fit
```

O ultimo comando gera um fit **virtual**, em diretorio isolado dentro de
`processor/Processor_home_testing/software_os_build/`. Ele nao escolhe os
terminais de expansao da placa e nao autoriza programar o SOF resultante.

## 3. Preparar o Arduino

1. Manter fios de sinal desconectados da FPGA. Conectar o UNO ao PC por USB.
2. Na IDE Arduino, abrir
   [software_os_io.ino](../io_module/software_os_io/software_os_io.ino).
3. Selecionar Arduino Uno e a porta real correspondente ao cabo USB. Compilar
   e carregar. Nao usar `io_module.ino` ou `microos_bridge.ino`.
4. Fechar o Monitor Serial antes de abrir o terminal Python, e vice-versa:
   apenas um programa pode ocupar a porta.

Alternativa CLI, se a toolchain local citada em [IO.md](IO.md) estiver instalada:

```powershell
& operating_system/build/toolchain/cli/arduino-cli.exe board list --config-file operating_system/build/toolchain/arduino-cli.yaml
& operating_system/build/toolchain/cli/arduino-cli.exe compile --config-file operating_system/build/toolchain/arduino-cli.yaml --fqbn arduino:avr:uno --build-path "$env:TEMP/cminus-software-os-io-build" operating_system/io_module/software_os_io
& operating_system/build/toolchain/cli/arduino-cli.exe upload --config-file operating_system/build/toolchain/arduino-cli.yaml --fqbn arduino:avr:uno --input-dir "$env:TEMP/cminus-software-os-io-build" --port COM_DO_UNO operating_system/io_module/software_os_io
```

Substituir COM_DO_UNO pela porta identificada, nao por um exemplo arbitrario.
O comando upload acima e instrucao para a bancada, **nao um upload ja realizado**.
O sketch atualizado imprime `BOOT software_os_io 115200` ao iniciar. Depois
mantem INPUT/OUTPUT e so avisa mudancas de erro SPI (`WARN SPI_BAD` ou
`WARN SPI_NO_VALID`) e recuperacao (`INFO SPI_RECOVERED`). Nao ha STATUS
periodico; silencio enquanto aguarda entrada e normal. INPUT/OUTPUT ainda
dependem de requests da FPGA. Se o monitor estiver totalmente vazio, seguir
o [diagnostico de serial](PASSO_A_PASSO_WSL.md#6-monitor-serial-totalmente-vazio)
antes de mexer no Quartus ou formatar EEPROM. Reabrir a fonte atualizada na
IDE e carregar novamente para substituir a versao com STATUS repetido.

## 4. Preparar a FPGA e a fiacao

Seguir [HARDWARE.md](HARDWARE.md) antes de energizar o conjunto. Resumo:

- D10 -> conversao 5/3,3 V -> SPI_CS_N; D11 -> conversao -> SPI_MOSI;
  D13 -> conversao -> SPI_SCK.
- SPI_MISO -> buffer 3,3/5 V -> D12; GND comum aos dois lados e conversores.
- Confirmar conector/terminal/pino do chip para cada sinal. Nao conectar ao
  JTAG, aos botoes ou a um header por aparencia. Nao unir os 5 V das placas.
- Usar a revisao SoftwareOS_EP4CE10, ja com LOCATION reais, VIRTUAL_SPI=0 e
  MIFs do kernel. Recompilar apos alterar o kernel; a validacao externa depende
  da conferencia eletrica e da bancada descrita no roteiro WSL.

O projeto para a placa fotografada e
`processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf`, EP4CE10E22C8.
`SoftwareOS.qpf`, EP4CE6E22C8, continua sendo apenas o baseline virtual.
Nao usar `MicroOS.qpf`
nem o projeto DE2-115/EP4CE115F29C7 para esta montagem.

## 5. Iniciar a sessao

Com montagem e revisao fisica aprovadas, manter a FPGA em reset durante a
abertura do serial (o UNO pode reiniciar ao abrir a porta). Aguardar boot do
UNO, habilitar a conversao com os niveis estaveis e so entao liberar a FPGA.
As duas pontas devem comecar a mesma sessao de transporte. Reset de uma ponta
com a outra executando pode perder a sincronizacao; nao faz formatacao do disco.

```powershell
python -m pip install pyserial
python -m serial.tools.list_ports -v
python -B -m operating_system.target.terminal --port COM_DO_UNO
```

Tambem serve Monitor Serial a **115200 baud, 8N1**, com fim de linha.
O terminal Python e apenas uma ponte textual. Ctrl+C encerra o terminal;
nao interrompe/termina os processos no FPGA nem grava o disco no PC.

O firmware mostra linhas com os seguintes formatos:

```text
OUTPUT pid=N token=N value=I
INPUT pid=N token=N
```

`N`/`I` representam numeros reais. Ao receber INPUT, digitar **somente um
inteiro decimal e Enter**. Nao enviar `PID valor`, nomes de arquivo ou comandos
textuais. As linhas atendem pedidos em ordem FIFO. Nao enviar um roteiro em
rajada: entrada sem pedido pendente pode ser descartada e o UART tem buffer finito.

## 6. Primeiro boot e menu

As tres tarefas ja estao na ROM e iniciam no boot, sem comando `run`.

1. PID 0 produz 1..4; PID 1 produz 101..104, intercalados por yield.
2. PID 2 solicita um inteiro para a demo de arquivo. Deixar esse INPUT sem
   resposta por um momento: os contadores devem continuar e terminar.
3. Digitar 65. Em volume montavel, a demo le o arquivo `demo` anterior, se
   existir, e grava um byte A. EEPROM virgem/corrompida retorna -5: nao se
   formata automaticamente.
4. PID 2 imprime 700 e solicita o proximo comando numerico.

| Numero | Proximas entradas, uma por INPUT | Acao |
|---|---|---|
| 0 | Nenhuma | Termina PID 2; nao desliga placas |
| 1 | Byte de 0..255, por exemplo 65 | Le `demo` anterior e substitui pelo byte |
| 2 | Confirmacao exata 12345 | Formata o volume; apaga todos os arquivos |
| 3 | Nenhuma | Mostra estado dos tres PIDs |
| 4 | Nenhuma | Mostra contexto salvo de PID 0 (nao PID escolhido) |

Para EEPROM nova, depois do primeiro erro -5, enviar 2, esperar novo INPUT,
enviar 12345, esperar o proximo menu e enviar 1 seguido de 65 quando pedido.
**Formatar e destrutivo**. Nao repetir por rotina em todo boot.

No primeiro boot, os valores indicam retorno de mount, tamanho anterior,
bytes anteriores (se houver) e resultado de escrita. No comando 1, nao se
repete o mount: a demo usa o volume ja montado. Valores 65/66 representam
bytes A/B, nao texto automaticamente decodificado. Estados: READY=1,
RUNNING=2, BLOCKED=3, TERMINATED=4. O menu nao lista nomes nem expoe toda a API.

## 7. Verificar persistencia fisica

Depois de formatar e concluir uma escrita de 65, reiniciar CPU/enlace de modo
coordenado, preservando EEPROM; nao formatar. No primeiro INPUT do novo boot,
enviar 66. A demo deve mostrar comprimento anterior 1 e byte anterior 65,
antes de substituir por B. Esperar a conclusao da escrita antes de cortar
alimentacao: commits podem levar segundos. Esse roteiro ainda precisa ser
executado nas placas; o resultado equivalente ja foi testado em bancada simulada.

## 8. Alterar programas e reconhecer limites

Editar tarefas e kernel em [kernel.cm](kernel.cm), compilar, testar e gerar
nova imagem FPGA com seus MIFs. Copiar um arquivo para o disco **nao o executa**.
Nao ha loader dinamico, preempcao, MMU ou isolamento de programas arbitrarios.

Baseline: tres tarefas estaticas, quatro arquivos de ate 64 bytes, nomes de
ate sete caracteres, um handle por PID. O menu e numerico e nao e uma shell
POSIX. A API de arquivos e contexto esta em [KERNEL.md](KERNEL.md).

Sem resposta de E/S, a tarefa solicitante pode permanecer bloqueada; outras
READY continuam, mas nao ha timeout de resposta apos aceite do pedido.
Nao reenviar fragmentos de um comando nem esperar que reconectar apenas o
terminal recupere o enlace. Diagnostico eletrico e sequencia de recuperacao:
[HARDWARE.md](HARDWARE.md). O PC nao precisa de imagem MicroFS nem provider.
