# Validacao do kernel C-minus

## Primeira sessao fisica da shell (2026-11-02)

O usuario informou sucesso e forneceu [trace da shell](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-shell-fisica-leitura.md):
banner, help, ls demo1, cat demoB e ps0/4,1/4,2/2. Pares avancam apos o prompt.
Depois forneceu [trace de edicao e copia](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-shell-fisica-edicao-copia.md):
ola no original e copia, ls com demo1/teste4/copia4. Depois informou sucesso
de cancelamento e rename/remove, sem nova transcricao. Persistencia desses
arquivos apos reinicio/desligamento ainda aguarda ensaio; pwd nao tem resposta
propria no trecho. Nao foi captura do
agente. Melhorias de ps, eco/editor e "$> ok pid X" registradas na tarefa;
sem alterar a imagem durante os testes.

## Shell textual executada na FPGA (2026-11-02)

- Suite final WSL:71testes PASS em32.513s, exit0. Inclui28casos do sketch
  e9casos da shell compilada, alem de kernel/ABI/ISA/build/timing.
- Fontes C-minus comuns separadas: kernel.cm + shell.cm + scheduler.cm;
  demo.cm preserva a interface numerica. Compilacao final shell8032/8192
  palavrasROM e981/1024dados/literais; numerico4068/4096 e742/1024.
  RAM2048 e ISA originais permanecem; nao ha interpretacao de comandos no UNO/PC.
- Os testes de shell executam suas instrucoes compiladas e verificam arquivos,
  copia, confirmacao, cancelamento, editor cheio, entradas invalidas, ausencia
  de autoformat, reboot, firmware antigo, erro de texto, disputa de terminal,
  inspecao limitada e limites de pilha observados. Nao garantem isolamento/MMU.
- Revisao do agente Arduino identificou corrida prompt/captura, buffer RXbulk
  compartilhado e perda de edicao em falha ao salvar; corrigidos e cobertos
  por regressao. Revisao do kernel por agente distinto do seu implementador;
  revisao do proprio firmware nao e uma segunda revisao independente completa.
- Arduino AVR UNO compilado:7728bytesflash,1095bytesSRAM,953livres para pilha.
  28casos do sketch real cobrem texto/op9atomico, FIFO, EBUSY sem reter SPI,
  versao, UART cheio e regressao de EEPROM/frames. Sem upload pelo agente.
- `python -B tools/run_software_os_shell.py`: PASS C_MINUS_SHELL no ModelSim;
  mesmas14linhas de entrada,179bytes de saida e448bytes finais de disco no
  modelo e RTL original. Comparacao nao inclui PHY/Arduino reais na mesma
  simulacao; os testes de sketch e PHY sao verificacoes complementares.
- `python -B tools/run_software_os_kernel.py`: demo numerica atual PASS no
  RTL em dois boots,118transferencias,4reads/5writes, dados65recuperados.
- `python -B tools/run_software_os_spi.py`: PASS nos dois periodos testados,
  CRC/ACK/retry/backpressure e reset. Nenhuma alteracao no PHY nesta entrega.
- Quartus20.1.1 `--flow compile SoftwareOS_Shell_EP4CE10`:exit0,0erros,
  12avisos. EP4CE10E22C8,3454/10320LEs(33%),327680/423936bitsRAM(77%),
  zero pinos virtuais, mesmo P1 11/7/2/3. SOF na pasta
  software_os_shell_ep4ce10_output. ROM_ADDR_WIDTH13 apenas nesta revisao.
  SHA256 do SOF final:32d6ac34a53a053add5efa280a11c0d5fe35a68727979e4e7f55f4dfe11c6350.
- Auto Fit inicial gerou setup-0.125ns. STANDARD FIT passou: setupmin0.321ns
  CLOCK_50 e2.024ns CPU; holdmin0.165ns. Auditoria adicional TimeQuest:
  no_clock0, clocksnaoignorados,UCP0. SDC nao foi afrouxado. SPI externo
  permanece falsepath; nao e qualificacao eletrica de cabo/divisor/retorno.
- Usuario comprovou gravacao e recuperacao apos reinicio na demo numerica:
  [trace fornecido](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-persistencia-fisica.md).
  Leitura e consultas da shell foram depois informadas pelo usuario acima;
  edicao/escrita/copia foram depois informadas acima; reinicio/desligamento
  com esses arquivos ainda aguardam ensaio nas placas.
  [SHELL.md](SHELL.md) orienta comecar por ls/cat demo sem formatar.

Comandos WSL: `python3 -B -m operating_system.target.build operating_system/target/kernel.cm --console shell`,
`python3 -B -m unittest discover -s operating_system/target -q`.
Os comandos ModelSim acima usam o Python Windows instalado neste PC.

## Console sem STATUS repetido (2026-11-02)

software_os_io.ino agora preserva BOOT/INPUT/OUTPUT e registra somente
mudancas entre enlace saudavel, parcialmente invalido e totalmente invalido,
com WARN SPI_BAD, WARN SPI_NO_VALID e INFO SPI_RECOVERED. Inicio saudavel
e repeticoes do mesmo estado ficam silenciosos. A janela continua de2s;
sem espaco UART o aviso e adiado, e janela vazia nao indica recuperacao.
Protocolo, kernel, armazenamento e imagem FPGA nao mudaram nesta alteracao.

- Suite completa no WSL:46 testes PASS em9.039s, incluindo14 do sketch real.
  Cobertura nova: silencio com enlace saudavel/UART cheio, INPUT/OUTPUT
  preservados, erros persistentes sem repeticao, transicoes e recuperacao.
- Compilacao AVR UNO:7090bytes flash,1089bytesSRAM,959bytes para pilha/locais.
- Nenhum upload ou teste fisico dessa versao foi executado pelo agente.
  Recarregar o sketch no UNO; nao e necessario recompilar o SOF.
- O trace historico abaixo contem STATUS da versao anterior e foi preservado.

## Primeiro trace funcional fornecido pelo usuario

Em2026-11-02 o usuario informou correcao de uma conexao incorreta e enviou
STATUS com1988validos/0invalidos/rx165,90. Depois enviou o
[primeiro console fisico](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-primeiro-console-fisico.md):
PIDs0/1 preservam contadores e avancam depois de INPUT doPID2, com bad0,
seguidos de mount/demo=-5 e menu700. Kernel cooperativo/E/S demonstrados
nesse trecho informado; volume ainda indisponivel. Formatacao, escrita e
persistencia fisica ainda aguardam ensaio. Nao foram testes executados pelo agente.

## Historico da verificacao eletrica anterior a correcao da conexao

Usuario forneceu loopback local UNO D11-D12 com1988quadrosvalidos/0invalidos
por janela, enquanto o enlace com FPGA apresenta~80%framesinvalidos. Tambem
informou resistencias dos divisores e continuidadeGND normais e enviou foto
da protoboard. Nao sao medicoes feitas pelo agente e nao provam causa da falha.

Preparado io_module/voltage_check/voltage_check.ino para medir DC com FPGA
desconectada: D10/D11/D13altos no boot, comandos0/1, D12entrada sem pull-up,
nenhum SPI ou EEPROM. CompilacaoAVR UNO passou com2056bytesflash/190bytesSRAM.
Nao houve upload pelo agente. Depois o usuario informou medidas DC normais,
sem valores numericos; a correcao posterior da conexao consta acima.

## Diagnostico do monitor vazio em 2026-11-02

Usuario informou sucesso do Programmer e nenhum texto no Monitor Serial.
Foi confirmado na fonte que o firmware antigo nao imprimia boot/heartbeat:
silencio nao localizava a falha. Acrescentados BOOT e STATUS com contadores
de frames recebidos/amostra dos dois primeiros bytes, sem modificar protocolo,
kernel ou EEPROM. O usuario apresentou BOOT/STATUS depois desse upload.
Essa versao historica foi substituida pelo console sem STATUS repetido acima.

- 12 testes do sketch real com shims passaram, incluindo novo caso de boot
  sem FPGA, CRC invalido/valido, UART sem espaco, contadores e wrap de micros.
- Suite completa do alvo no WSL:44 testes PASS em7.434s.
- Arduino AVR Uno:6992bytes flash,1088bytesSRAM,960bytes para pilha/locais.
- Nenhum upload, abertura da COM ou teste fisico foi feito pelo agente.
  A causa da ausencia de console ainda nao foi comprovada; nao atribuir
  automaticamente a MISO direto, cabo ou FPGA sem resultados do diagnostico.

## Atualizacao EP4CE10 em 2026-11-02

- Criados SoftwareOS_EP4CE10.qpf/qsf, sem alterar o baseline EP4CE6 virtual.
  Mesmo RTL/kernel, pinos CS11/MOSI7/SCK2/MISO3, VIRTUAL_SPI=0, ROM/RAMMIF.
- Build e aceite C-minus via Python3 no WSL passaram:3996/4096 ROM e548/1024
  dados/literais. Duas tarefas terminam antes do INPUT, persistencia entre
  boots, formatacao explicita e entrada-1 continuam PASS.
- Quartus20.1.1 --flow compile SoftwareOS_EP4CE10:exit0,0erros,12avisos,
  SOF gerado em software_os_ep4ce10_output/SoftwareOS_EP4CE10.sof.
- Fitter: EP4CE10E22C8,3469/10320 LEs(34%),196608/423936 bitsRAM(46%),
  zero pinos virtuais. Relatorio.pin confirma 11/7/2/3 e3.3-VLVTTL no banco1.
- TimeQuest: setupmin0.551ns CLOCK_50/2.443ns CPU; holdmin0.166ns. Clocks
  50MHz/10kHz presentes; tres cantos com TNS0. O SDC ainda exclui I/O externo.
  Auditoria adicional por quartus_sta/check_timing/report_sdc/report_ucp passou:
  no_clock0, nenhum clock ignorado e seis contagens UCP0. Relatorios ficam
  no diretorio software_os_ep4ce10_output junto do SOF.
- Avisos incluem saida SEG[7] constante, portas ROM sem uso, otimizacao DSP,
  drive strength nao explicitado (Fitter8mA), licencaLogicLock e requisitos
  eletricos AN447. Nao e compilacao sem avisos nem certificacao do cabo.
- Revisao independente conferiu QSF, parametros e igualdade MIF/HEX/manifesto;
  sem novos achados criticos nesse escopo. Nenhum RTL de execucao foi mudado.
- O usuario forneceu log de upload UNO pelaCOM9,6560bytes escritos/verificados.
  Isso nao e teste SPI, nem upload executado pelo agente. Nao houve programacao
  FPGA ou ensaio eletrico. COM9 e a porta daquela sessao, nao uma constante.

Roteiro atual: [PASSO_A_PASSO_WSL.md](PASSO_A_PASSO_WSL.md).

## Evidencias anteriores

Revisao dos guias em 2026-10-16: comando de build do kernel repetido com
sucesso (3996/4096 ROM, 548/1024 dados/literais); compilacao UNO repetida
(6560 bytes flash, 1078 bytes SRAM). Conferidos flags de compile/upload na
CLI instalada, links locais e whitespace. Nenhum upload ou novo ensaio
eletrico foi realizado. Foto OMDAZZ inspecionada, sem mapa de headers legivel.
Uso: [USAGE.md](USAGE.md); ligacoes e limites: [HARDWARE.md](HARDWARE.md).

Implementacao: 2026-10-14; fechamento RTL e verificacoes: 2026-10-15.
Evidencias exclusivas do perfil software-os. O fit e os testes
do antigo microos_core.v nao comprovam esta arquitetura. Nenhuma programacao
de FPGA, upload no UNO ou ligacao fisica foi executada.

## Resultados executados

| Verificacao | Resultado |
|---|---|
| python -B -m operating_system.target.build operating_system/target/kernel.cm | PASS: 3996/4096 palavras ROM, 548/1024 dados/literais; RAM total2048x32 |
| python -B -m operating_system.target.verify | PASS: kernel compilado, 59 transferencias de contexto, 56693 passos no primeiro boot |
| python -B -m unittest discover -s operating_system/target -v | 43 testes PASS em21.748s, incluindo API de arquivos, compilacao C-minus, sketch UNO e auditoria TimeQuest |
| python -B -m unittest discover -s operating_system/tests | 103 regressoes anteriores PASS em24.150s; nao substituem o aceite do perfil novo |
| python -B compiler/codegen/assembler_regressions.py | PASS; perfis de instrucoes separados |
| WSL make -C compiler test_analysis | Seis casos PASS pelo agente compilador; VPP opcional ausente/skip |
| python -B tools/run_software_os_kernel.py | PASS ModelSim: integrated.v original, dois boots,118 transferencias, quatro leituras/cinco escritas de bloco |
| python -B tools/run_software_os_spi.py | PASS:49 transacoes por configuracao, meios periodos4000/80/137ns; CRC, ACK, duplicatas, flags reservadas e backpressure |
| Arduino CLI, fqbn arduino:avr:uno | Compilou:6560 bytes flash,1078 bytes SRAM estatica;970 bytes restantes para pilha/locais; sem upload |
| ModelSim software_os_divider_tb | 216 casos signed PASS, incluindo limites de 32 bits; DIV sem mudar a ISA |
| python -B tools/run_software_os_rtl.py --fit | Exit0: core, top fisico simulado, legado, divisor e fit/timing/auditoria de clocks aprovados |

O aceite confirma contadores1..4/101..104 enquanto PID2 espera INPUT; estados
[4,4,3] antes da entrada. Primeiro input65: saidas PID2 [0,0,1,700]. Reinicio de
CPU/RAM preservando apenas blocos: input66 produz [0,1,65,1,700]. O filesystem
que monta, le e escreve esses dados e codigo C-minus executado pela CPU.

EEPROM nao formatada retorna erro, sem apagamento automatico; comando de
formatacao explicita e demonstrado. INPUT-1 e transportado sem ser confundido
com RX vazio, usando AVAIL. A demo rejeita esse valor como byte e continua
funcionando. O teste de firmware simula cortes em cada byte programado e
exercita o codigo do sketch, nao uma reimplementacao Python de seu controlador.

## Revisao e diferencas de alcance

- Revisao independente confirmou kernel/filesystem em C-minus e modelo com
  apenas uma CPU, sem escalonador Python. Testes de API/ABI foram adicionados.
- Foram corrigidos globais sujos em caminhos condicionais, preservacao de
  argumentos/temporarios e materializacao de literais em enderecos acima511.
- Corrigida divergencia de flags reservadas entre os endpoints SPI.
- A revisao identificou que o clock CPU do primeiro SDC nao encontrava o
  registrador. A restricao foi corrigida para falhar explicitamente se o clock
  alvo nao existir; resultados anteriores nao certificam timing.
- Revisao final independente: sem novos achados; DIVS, predicado falso,
  operandos sobrepostos, commit unico e reset em WAIT/READY/COMMIT passaram
  em cinco clocks, incluindo10kHz. O bench foi integrado como
  tests/software_os_div_handshake_tb.v e ao runner para repeticao automatica.
- O bench RTL do kernel fornece respostas de bloco/terminal diretamente aos
  FIFOs. SPI e firmware possuem ensaios proprios. Nao e um ensaio fisico nem
  uma simulacao conjunta do microcontrolador AVR e dos cabos.

## Fit e timing

Primeiro fit do datapath original estendido excedeu o EP4CE6: 6668 nos
combinacionais para 6272 disponiveis. A leitura de contexto passou a compartilhar
o mux Rh, reduzindo area sem banco de processos em hardware. O divisor
combinacional original ainda falhava em timing, com setup -137.030 ns.

No perfil SOFTWARE_OS, DIV agora usa uma unidade iterativa e espera seu
commit antes de avancar PC/flags; resultado, registradores e formato da
instrucao permanecem. Nao e preempcao. O perfil legado conserva seu caminho
anterior. Desvios e STORE tambem evitam o mux aritmetico quando a operacao
original e apenas repassar operand2 ou Rh, respectivamente.

Fit aprovado em 2026-10-15: **3457/6272 LEs (55%)**, 1869 registradores,
**196608/276480 bits de memoria (71%)**, seis multiplicadores de 9 bits.
Clock base50MHz e CPU10kHz estao explicitamente restritos. Pior setup:
**0.058 ns em CLOCK_50**, **1.826 ns na CPU**; pior hold global **0.166 ns**.
TNS zero nos cantos analisados; quatro cadeias sincronizadoras reconhecidas.
Margem de setup pequena: montagem fisica exige novo fit/timing.

O check independente de TimeQuest passou: nenhum registrador sem clock,
nenhum comando de clock ignorado, CPU/base presentes e contagens de caminhos
nao restritos zero. A validacao le as contagens do report_ucp, sem confundir
a tabela de clocks corretamente restritos com uma lista de falhas.

Evidencia revisada em software_os_build/fit_kernel_456656/ e repeticao final
exit0 em processor/Processor_home_testing/software_os_build/fit_kernel_462736/:
fit/sta.summary, clocks.txt, timing_checks.txt, ignored_sdc.txt e
unconstrained_paths.txt. O runner congela fontes, hashes e imagens para cada
fit isolado. Permanecem avisos de sintese e exclusoes explicitas do I/O externo;
nenhum SOF virtual deve ser usado para montagem.

## Limites conhecidos

- Tres tarefas mais contexto do kernel, um espaco de memoria compartilhado e
  pilhas por convencao. Sem preempcao, MMU, loader ou isolamento de ponteiros.
- Menu inteiro, nao shell textual geral. API C-minus de arquivos e maior que
  o subconjunto do menu. Diagnostico de registradores e snapshot salvo PID0;
  nao ha monitor generico de memoria arbitraria exposto ao usuario nesta versao.
- Quatro arquivos64bytes, nomes7caracteres, um handle/PID. EEPROM pequena e
  sujeita a desgaste/latencia; sem SD. Snapshot atomico e por bloco, nao uma
  transacao multibloco de arquivo; sem journal ou recuperacao automatica.
- Nao ha timeout para resposta depois de request aceito. Desconexao pode
  deixar o solicitante bloqueado; nao necessariamente para outros READY.
- Tokens finitos e enlace com reset coordenado; nao existe exactly-once
  permanente entre resets. O cliente PC apenas apresenta/captura texto.

Guia fisico: [HARDWARE.md](HARDWARE.md). Contrato: [CONTRACT.md](CONTRACT.md).
