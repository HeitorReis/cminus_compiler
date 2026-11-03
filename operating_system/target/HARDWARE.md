# Bancada: SO C-minus, FPGA original e UNO

**Perfil preemptivo de dez programas:** [guia de carga e teste](../preempt/README.md).
Usa `PreemptOS_EP4CE10.qpf`, `preempt_os_ep4ce10_output/PreemptOS_EP4CE10.sof`
e `preempt_os_io.ino`. Mantem exatamente P1 11/7/2/3, GND e as exigencias
eletricas deste guia. Compilacao/timing internos passaram; o novo conjunto
ainda nao foi testado fisicamente. O texto abaixo descreve o perfil cooperativo.

**Shell textual nova:** usar [SoftwareOS_Shell_EP4CE10.qpf](../../processor/Processor_home_testing/SoftwareOS_Shell_EP4CE10.qpf)
e `software_os_shell_ep4ce10_output/SoftwareOS_Shell_EP4CE10.sof` para ls/cat/nano.
Roteiro: [SHELL.md](SHELL.md). Mesmos P1 11/7/2/3, tensoes, alimentacao e reset;
ROM8192 somente nessa revisao. SoftwareOS_EP4CE10 abaixo preserva a demo
numerica com ROM4096. Nao misturar MIFs/SOFs. O usuario comprovou a demo
fisica com gravacao e leitura apos reinicio; a shell nova aguarda ensaio.

Guia do perfil corrigido, atualizado em 2026-11-02. Substitui, para esta arquitetura, os
comandos de montagem do prototipo com kernel RTL e filesystem no PC.
O usuario apresentou log de upload UNO concluido e verificado pela COM9.
O agente nao programou a FPGA nem executou ensaio fisico do enlace.

**Pinagem definida neste guia:** usar P1 nos contatos rotulados **11, 7, 2 e 3**,
conforme tabela e desenho da secao 3.1. Os closes de 2026-10-26 permitem ler a
serigrafia. Sao GPIOs escolhidos para SPI, nao pinos SPI fixos de fabrica.
**Novo projeto separado em 2026-11-02:**
[SoftwareOS_EP4CE10.qpf](../../processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf),
dispositivo EP4CE10E22C8, pinos reais e VIRTUAL_SPI=0. Compilacao e timing
interno passaram; nao houve ensaio eletrico. O baseline SoftwareOS.qpf continua
EP4CE6 e virtual e nao deve ser programado nesta placa.
O [roteiro WSL/Quartus](PASSO_A_PASSO_WSL.md) informa comandos, caminho do SOF
e onde parar antes de gravar se a montagem nao estiver conferida.
O [guia de uso](USAGE.md) separa a verificacao no PC da operacao na bancada.

## 1. Distribuicao fisica

```text
PC: teclado e tela, somente terminal serial
          |
          | USB, texto ASCII, 115200 baud
          v
UNO R3: modulo E/S e disco bruto em EEPROM
          |
          | SPI modo 0, 125 kHz, quadros de 8 bytes com CRC/ACK/SEQ
          v
Conversores de nivel direcionais 5 V <-> 3,3 V
          |
          v
Placa OMDAZZ fotografada: EP4CE10E22C8N
  Datapath original + RX/TX nao bloqueantes + transferencia de contexto
          |
          v
  ROM: kernel.cm compilado + task0/task1/task2
  RAM: PCBs, contextos, filas, filesystem e pilhas

PC -- USB-Blaster -- JTAG da RZ301 (somente programacao)
UNO GND ------------ GND da RZ301 (referencia comum)
```

O PC nao monta volume, nao atende requests e nao escolhe processos. As classes
Python de CPU/periferico sao somente bancada de testes. O arquivo EEPROM
nao existe no PC em producao: os bytes ficam na EEPROM do UNO.

## 2. Firmware e projeto corretos

| Componente | Selecionar |
|---|---|
| SO | [kernel.cm](kernel.cm), compilado com perfil software_os |
| FPGA domestica, fonte do projeto | SoftwareOS.qpf, datapath integrated.v original estendido; QSF atual EP4CE6E22C8 |
| FPGA da foto, projeto de bancada | SoftwareOS_EP4CE10.qpf, EP4CE10E22C8 (chip marcado EP4CE10E22C8N); atribuicoes P1 da secao 3.1 |
| Arduino | io_module/software_os_io/software_os_io.ino |
| PC | python -B -m operating_system.target.terminal --port PORTA_REAL |

Nao usar MicroOS.qpf, microos_bridge.ino ou operating_system.console neste
ensaio: pertencem a arquitetura anterior rejeitada. Nao usar io_module.ino,
que envia somente 0..7 pelo barramento paralelo. Nao misturar SOFs/pinagens
EP4CE6, EP4CE10 e DE2-115/EP4CE115. O fit EP4CE6 registrado nao vale como fit
EP4CE10. O sufixo N da marcacao nao deve ser acrescentado ao nome do dispositivo
seletor do Quartus: selecionar EP4CE10E22C8.

## 3. Ligacoes

Desligar ambas as placas antes de montar. Necessarios: cabos de dados USB,
fonte correta da FPGA, USB-Blaster, conversores identificados, jumpers curtos
e multimetro. Nenhum modulo SD e necessario para este disco inicial.

### 3.1. Onde cada fio vai

Usar os conectores identificados como DIGITAL no UNO. D10 significa o furo
marcado 10 na placa, nao a perna 10 do ATmega. O sinal pode estar descrito como
COPI em vez de MOSI e CIPO em vez de MISO no pinout oficial.

**Orientacao:** placa vista por cima como na primeira foto nova: USB e display
em cima, FPGA ao centro, SDRAM embaixo e conectores VGA/UART a direita. **P1 e
o header amarelo horizontal acima do FPGA**, nao P2 (abaixo) nem P3 (vertical
a direita). A fileira superior fica do lado do USB/display; a inferior fica
do lado do chip FPGA. Contar as colunas desde a esquerda, incluindo 5V e 3V3.

| UNO R3 | Sinal RTL | Conversao no caminho | Contato exato em P1 | Posicao nesta orientacao | Location no QSF fisico |
|---|---|---|---|---|---|
| D10 | SPI_CS_N | UNO 5 -> FPGA 3,3 V | **11** | Superior, 3a coluna | PIN_11 |
| D11 | SPI_MOSI | UNO 5 -> FPGA 3,3 V | **7** | Superior, 4a coluna | PIN_7 |
| D13 | SPI_SCK | UNO 5 -> FPGA 3,3 V | **2** | Superior, 5a coluna | PIN_2 |
| D12 | SPI_MISO | FPGA 3,3 -> UNO 5 V, retorno | **3** | Inferior, 5a coluna, diretamente abaixo de 2 | PIN_3 |
| GND | Referencia comum | Sem conversao | **GND** | Ultima coluna de P1, extrema direita; qualquer das duas fileiras | Rede GND, nao GPIO |

Os rotulos 11/7/2/3 sao os numeros das redes/pinos do FPGA impressos na placa,
**nao** posicoes 11/7/2/3 contadas no header. Nao soldar fios nas pernas do
chip. Em particular, o contato rotulado **2** nao e o segundo: o segundo tem
rotulo **3V3** e e alimentacao. A tabela usa rotulos mais posicao para evitar
essa confusao. Nao foi inventada uma numeracao oficial de terminais P1.1 etc.

```text
P1, visto por cima; USB/display acima; FPGA abaixo

Coluna contada:       1     2       3        4         5        6    ...   ultima
Fileira superior:   [5V] [3V3]  [11/CS]   [7/MOSI]  [2/SCK]  [144]  ...   [GND]
Fileira inferior:   [5V] [3V3]  [24]      [10]      [3/MISO]  [1]    ...   [GND]
MISO e o contato [3] na fileira inferior, diretamente abaixo de [2].

UNO D10 ---> conversao 5/3,3 V ---> P1 [11]   SPI_CS_N
UNO D11 ---> conversao 5/3,3 V ---> P1 [7]    SPI_MOSI
UNO D13 ---> conversao 5/3,3 V ---> P1 [2]    SPI_SCK
UNO D12 <--- buffer 3,3/5 V <------ P1 [3]    SPI_MISO
UNO GND ---- GND dos conversores -- P1 [GND] extremo direito
```

MOSI liga em MOSI e MISO em MISO: nao cruzar como TX/RX de UART. O UNO gera o
clock e seleciona a FPGA, nao o contrario. Nao ha fio extra de ACK/READY: a
confirmacao viaja nos quadros SPI. USB do UNO vai ao PC; USB-Blaster vai ao
JTAG da FPGA, nao aos pinos D10..D13. Nao usar D0/D1, A4/A5 ou D2..D5 neste
perfil. Remover a fiacao do ensaio paralelo antigo, se houver.

**Por que esses GPIOs:** o [pinout com marca OMDAZZ](https://raw.githubusercontent.com/DmitryZlobec/yrv-omdazz/main/Plus/boards/omdazz/omdazz_pinout.jpg)
identifica 11/7/2/3 como LCD D7/D6/D4/D3. Na foto, o conector de LCD J4 esta
vazio. Esta escolha reaproveita essas linhas sem um LCD conectado; **nao
conectar LCD nem outra expansao a J4/P1 ao usar este SPI**. O pinout e uma
tabela de hardware espelhada em repositorio externo, nao o esquema da revisao
medida. As fotos confirmam a serigrafia e a ausencia visivel de LCD; ainda
conferir continuidade/banco VCCIO da placa antes de aplicar sinais.

Evitar P3 para esta escolha: 84..87 sao LEDs, 88..91 sao teclas/chaves, 98/99
sao I2C, 100 e IR e 101/103/104/105/106 sao VGA no mesmo pinout. Nao basta um
contato estar num header para estar livre de perifericos onboard. P2 tambem
compartilha muitas linhas com SDRAM. O SPI sera definido na logica FPGA, nao
habilitado por ligar um fio a um contato que ja tivesse essa funcao de fabrica.

O mapa acima nao dispensa conversao de nivel, fit para o dispositivo correto
ou medicao de tensoes. CLOCK_50/PIN_23 e RESET_N/PIN_25 sao conexoes onboard,
nao fios do Arduino. DE2-115 exige outro mapa/projeto. Conversor real e suas
posicoes de canais continuam pendentes de identificacao; nao usar 5 V direto.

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

### 3.4. O que a foto da bancada confirma

Os dois closes fornecidos pelo usuario em **2026-10-26** substituem a lacuna
da foto geral de 2026-10-16: agora P1/P2/P3, suas serigrafias e a marcacao
EP4CE10E22C8N estao legiveis. Copias sem alteracao preservadas neste guia:

- [Foto 1: P1, P2 e chip](images/omdazz-p1-chip-2026-10-26.png).
- [Foto 2: P3 e perifericos](images/omdazz-p3-2026-10-26.png).

Orientacao: fotos como enviadas, USB e display acima, conectores metalicos
grandes a direita. Desenho de localizacao; a ligacao exata esta na secao 3.1.

```text
                   BORDA SUPERIOR DA FOTO
             USB da placa   header preto   display
       +--------------------------------------------+
       | OMDAZZ                                     |
       |       P1: amarelo horizontal superior      | PS/2
       |                                            |
 flat  | JTAG        FPGA       P3: amarelo          | UART
cinza->| (rotulo     central    vertical a direita   |
       | JTAG visivel)                               | VGA
       |       P2: amarelo horizontal inferior      |
       | RESET                         botoes       |
       +--------------------------------------------+
```

P3 tem 3V3/5V no topo e GND/GND embaixo; nao confundir esses terminais de
alimentacao com GPIOs. P1 tem 5V/3V3 nas duas primeiras colunas e GND na ultima.
A marca EP4CE10E22C8N no chip prevalece sobre a antiga suposicao EP4CE6 do
projeto. A foto nao mede tensoes, continuidade, timing nem comprova que o SO
executou. O modulo da protoboard da foto anterior aparenta ser de alimentacao,
nao um conversor logico; modelo do conversor ainda precisa ser informado.

## 4. Conferir software antes da montagem

Na raiz do repositorio:

```powershell
python -B -m operating_system.target.build operating_system/target/kernel.cm
python -B -m operating_system.target.verify --report operating_system/target/build/acceptance.json
python -B -m unittest discover -s operating_system/target -v
python -B tools/run_software_os_kernel.py
python -B tools/run_software_os_rtl.py --fit
python -B tools/run_software_os_spi.py
```

Build usa o compilador C-minus existente, com extensoes de intrinsecos. Gerados:
ROM/RAM HEX e MIF, manifesto e image.asm em target/build. A primeira ROM e o
kernel real, nao uma CPU/scheduler Python. O teste RTL instancia integrated.v.
Verificacao Python e fit virtual nao certificam montagem fisica.

## 5. Preparar uma revisao FPGA fisica

**Para a placa fotografada, a revisao ja foi criada:** abrir
`processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf`. Nao repetir a
criacao manual abaixo: ela descreve os requisitos agora aplicados nesse
projeto, enquanto SoftwareOS.qpf permanece intacto para o baseline virtual.
O novo QSF aponta a `../../operating_system/target/build/rom.mif` e `ram.mif`;
compilar o kernel antes e repetir a compilacao Quartus sempre que ele mudar.

1. Gerar as imagens atuais do kernel, conforme o roteiro WSL. Nao compilar
   um top com parametros de memoria vazios esperando que carregue o SO.
2. Abrir SoftwareOS_EP4CE10.qpf, que ja define o dispositivo fotografado,
   mapa P1, padroes3.3V e VIRTUAL_SPI=0. Nao copiar o SOF do baseline virtual.
3. Conferir GPIOs e banco VCCIO na placa. O Pin Planner nao comprova o caminho
   no circuito impresso ou a tensao do conector. Deixar LCD/J4 sem conexao.
4. Manter CLOCK_50/PIN_23 e RESET_N/PIN_25 desta revisao; nao transplantar
   restricoes DE2-115. Nao mudar CPU_HALF_PERIOD sem atualizar o SDC.
5. Repetir sintese/fit/TimeQuest apos alterar kernel ou projeto. O SDC herdado
   exclui caminhos externos SPI: nao certifica cabo, divisor ou conversor.
   A validacao externa e a revisao da montagem continuam requisitos de bancada.
6. Apos conferir relatorios e montagem, seguir a etapa controlada de Programmer
   no roteiro WSL. O agente nao executou Start nem ensaio de placa.

Trecho **ja aplicado no novo SoftwareOS_EP4CE10.qsf**, nao uma mudanca que o
usuario ainda precise colar. O arquivo SoftwareOS.qsf original continua virtual:

```tcl
set_global_assignment -name DEVICE EP4CE10E22C8
set_location_assignment PIN_11 -to SPI_CS_N
set_location_assignment PIN_7  -to SPI_MOSI
set_location_assignment PIN_2  -to SPI_SCK
set_location_assignment PIN_3  -to SPI_MISO
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to SPI_CS_N
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to SPI_MOSI
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to SPI_SCK
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to SPI_MISO
set_parameter -name VIRTUAL_SPI 0
```

Conservar caminhos ROM_MIF/DATA_MIF para as imagens do kernel e a restricao
dos clocks. Conferir no relatorio de parametros que VIRTUAL_SPI=0 foi aplicado.
O trecho nao e um projeto completo, nao carrega uma ROM sozinho e nao substitui
constraints de I/O. Em 2026-11-02 houve fit com estes pinos fisicos, mas nao
qualificacao eletrica ou temporal dos caminhos externos SPI. Resultados:
3469/10320 LEs (34%), 196608/423936 bits de memoria (46%), zero pinos virtuais,
setup interno minimo0.551ns e holdmin0.166ns. Compilacao:0erros,12avisos.

SOF do novo projeto, relativo a Processor_home_testing:
`software_os_ep4ce10_output/SoftwareOS_EP4CE10.sof`. O SDC herdado ainda exclui
os caminhos externos SPI; nao e garantia de funcionamento de conversor,
divisor ou MISO direto. Nao confundir esse fit com um teste das placas.

O display onboard recebe a saida OUT legada. Como o kernel usa o stream TX,
nao esperar os contadores no display sem uma adaptacao explicita. Ler as
saidas no terminal. LED tambem nao e ACK do protocolo.

O fit interno virtual **EP4CE6 anterior** passou com 55% de LEs e 71% de memoria, mas a menor
folga de setup e de apenas 0.058 ns. Nao reutilizar esse numero como garantia
de sinal externo. A unidade DIV sequencial conserva a ISA original e muda
somente sua latencia no perfil do SO; nao aumentar clocks sem nova validacao.

## 6. Carregar o UNO e estabelecer a sessao

1. Sem fios de sinal conectados, selecionar UNO/porta real na IDE Arduino e
   carregar software_os_io.ino. Build sem upload tambem esta descrito em
   [IO.md](IO.md).
2. Desligar, montar conversao e GND, medir, conectar GPIOs somente com mapa
   confirmado e programar a FPGA com o SOF fisico aprovado.
3. O enlace exige reset coordenado. Ao abrir USB serial, UNO pode reiniciar
   automaticamente: manter FPGA em reset durante essa abertura, aguardar
   inicializacao do UNO e depois liberar o reset da FPGA. Evitar reset de
   apenas uma ponta com requests pendentes.
   Usar o estado de habilitacao/inicializacao definido para o conversor
   validado. Se nao for possivel confirmar o fim do boot do UNO, observar CS
   alto e polls SPI estaveis com instrumento. O firmware atualizado imprime
   BOOT mesmo sem FPGA e avisos somente nas mudancas de erro/recuperacao SPI.
   Nao ha STATUS periodico; BOOT nao e confirmacao de enlace. Para
   monitor totalmente vazio, usar o diagnostico de UNO isolado do roteiro WSL.
4. Abrir terminal textual, nao a ponte binaria antiga:

```powershell
python -m pip install pyserial
python -B -m operating_system.target.terminal --port COM_DO_UNO
```

Substituir COM_DO_UNO pela porta real. Qualquer monitor serial textual com
115200 e envio de newline pode cumprir o mesmo papel. O firmware pergunta
INPUT pid=... token=...; digitar apenas o inteiro, nao o PID junto.
Se a porta real nao esta identificada, nao usar COM3..COM6 por suposicao.

## 7. Primeiro ensaio e persistencia

Os contadores PID 0/1 devem emitir 1..4 e 101..104. PID 2 pede um byte inicial;
deixar esse input sem resposta e confirmar que os pares conseguem terminar.
Depois digitar 65 (ASCII A) e observar os resultados de mount/demo.

EEPROM virgem retorna -5, sem formatacao automatica. No menu do C-minus, 700
marca a espera por comando:

| Digitar | Efeito |
|---|---|
| 2, depois 12345 quando solicitado | Formatacao explicita; apaga o volume |
| 1, depois 65 | Le conteudo anterior de demo e substitui por byte A |
| 3 | Mostra estados das tres tarefas |
| 4 | Mostra contexto salvo do PID 0: 32 registradores, PC, link, flags |
| 0 | Termina a tarefa do menu |

Cada numero deve ser enviado em sua propria linha, em resposta a um INPUT.
Depois da escrita, reiniciar coordenadamente CPU/enlace, conservando EEPROM.
Enviar 66: o C-minus deve mostrar comprimento anterior 1 e byte anterior 65,
antes de substituir por B. Isso e teste fisico ainda a realizar, nao resultado
ja obtido na placa.

Capacidade: quatro arquivos de 64 bytes, nomes de ate sete caracteres e um
handle por PID. API de rename/remove existe no C-minus, mas o menu inicial nao
expoe todas as operacoes. Nao ha loader de executaveis, MMU ou preempcao.

## 8. Diagnostico e registro

| Sintoma | Conferir |
|---|---|
| Sem texto/INPUT | Porta, sketch correto, reset coordenado, ROM/MIF do kernel, SPI/GND/niveis |
| Contadores param junto com INPUT | Kernel/ROM incorreto ou regressao de escalonamento; repetir bench RTL |
| -5 no disco novo | Esperado: formatar explicitamente se puder apagar |
| -5 depois de falha de transporte | Corrigir link, reset coordenado e remontagem; nao reenviar meio comando |
| -22 | Entrada/contagem/nome invalido; a demo de arquivo aceita byte 0..255 |
| -16 | Handle/arquivo ocupado ou commit de disco em andamento |
| MISO dirigido com CS alto | VIRTUAL_SPI=0, CS e OE do buffer |
| Blaster ausente | Cabo, driver, alimentacao e orientacao JTAG |
| Modelo passa, placa nao | Pinagem real, tensoes, parametros, latencias, CDC e timing externo |

Multimetro nao comprova CRC/pulsos. Registrar revisoes, conversores, fontes,
mapa conector/terminal, tensoes, manifesto/SOF, firmware e transcricao serial.
Escritas EEPROM sao lentas e desgastam celulas; nao usar o ensaio como teste de
estresse indefinido. Protecao dual-bank e por bloco, nao uma transacao atomica
de todo o filesystem. Mais limites em [KERNEL.md](KERNEL.md) e [IO.md](IO.md).
