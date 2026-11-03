# Relatorio de alteracoes por funcao: microOS cooperativo

> Registro historico da primeira implementacao. Em 2026-10-14 o usuario
> esclareceu que kernel RTL e filesystem no PC NAO atendem a disciplina.
> A correcao para kernel C-minus esta em
> [target/README.md](D:/LocalVSCodes/cminus_compiler/operating_system/target/README.md).

Elaborado em 2026-10-14, sobre a implementacao e os ensaios registrados em
2026-10-13. Este e um log funcional: organiza o que mudou pelo problema
resolvido, e nao pela ordem dos arquivos ou por uma cronologia de commits.

## 1. Escopo e como interpretar este log

O estado anterior era um compilador C-minus com processador para executar um
programa por vez e uma interface Arduino de entrada numerica manual. Existiam
planejamentos de SO, mas nao a implementacao integrada descrita abaixo.

O resultado e um perfil novo, opt-in, de microOS cooperativo: ate quatro
programas estaticos, contexto por tarefa, bloqueio seletivo de I/O e servicos
externos de console/arquivos. O projeto legado permanece separado.

O comparativo foi conferido no diff dos fontes existentes, nos novos fontes,
nos testes e nas evidencias da tarefa. Como o trabalho foi feito sobre um
worktree ja modificado e sem commit proprio, `git diff` isoladamente nao e um
log exato desta entrega: nao inclui arquivos novos ainda nao rastreados e
tambem mostra mudancas anteriores que nao foram feitas pelo microOS.

**Nao atribuidas a esta implementacao:** reorganizacao preexistente de
`reports/SO`, `reports/compiladores` e `reports/processador`; renomeacao das
pastas de skills para prefixos numerados; alteracoes anteriores em AGENTS.md,
compiler/docs/hierarquia.txt e regras de LaTeX do .gitignore. As exclusoes que
aparecem nessas arvores nao significam que removemos esse material como limpeza
do microOS. Nao foi realizada remocao ampla de codigo legado nem consulta a
`reference/`.

## 2. Separar a execucao microOS da execucao legada

**Antes:** as ferramentas e o hardware compartilhavam o contrato do processador
de programa unico. Nao havia uma selecao integrada de ABI e servicos de SO.

**Agora:** o builder habilita `CMINUS_MICROOS=1` no front-end e `microos=True`
no back-end/assembler. O novo hardware possui projeto Quartus proprio. Compilar
um programa legado nao habilita implicitamente as instrucoes novas.

| Onde | O que mudou |
|---|---|
| [CONTRACT.md](D:/LocalVSCodes/cminus_compiler/operating_system/CONTRACT.md) | Novo contrato canonico de execucao, memoria, ABI, quadros e responsabilidades. |
| [__init__.py](D:/LocalVSCodes/cminus_compiler/operating_system/__init__.py) | Novo pacote Python para invocar ferramentas com `python -m operating_system...`. |
| [build.py](D:/LocalVSCodes/cminus_compiler/operating_system/build.py) | Seleciona explicitamente o perfil em todas as etapas da compilacao. |
| [MicroOS.qpf](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/MicroOS.qpf) | Novo projeto Quartus independente do projeto legado. |
| [run_machine_code.py](D:/LocalVSCodes/cminus_compiler/tools/run_machine_code.py) | O runner legado rejeita Type=10/SYS com diagnostico, evitando executar a imagem pelo perfil errado. |

**Efeito pratico:** os projetos domestico e DE2-115 nao foram fundidos. O alvo
novo validado e RZ301/EP4CE6E22C8; nao ha uma portabilidade fisica pronta para
DE2-115/EP4CE115F29C7.

## 3. Reconhecer chamadas de sistema no compilador

**Antes:** a linguagem nao oferecia os builtins do novo SO. `input/output`
tinham lowering para as instrucoes antigas de periferico.

**Agora:** o perfil microOS reconhece chamadas de servico e valida seus tipos e
quantidades de argumentos antes de gerar codigo de maquina.

| Onde | O que mudou e como funciona |
|---|---|
| [symbol_table.c](D:/LocalVSCodes/cminus_compiler/compiler/src/symbol_table.c) | `initSymbolTable` insere yield, exit, getpid e os_open/read/write/close/remove/rename apenas com a variavel de perfil ativa; registra tipos escalares e vetores. |
| [semantic.c](D:/LocalVSCodes/cminus_compiler/compiler/src/semantic.c) | Impede redeclarar os builtins habilitados, preservando o contrato das chamadas. |
| [constants.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/constants.py) | Centraliza IDs de servicos e limites de 224 palavras de dados e 4096 de codigo. |
| [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py) | `emit_call` gera SYS para esses builtins, inclusive input/output; o fim de main gera exit(0), em vez do ret legado. |
| [assembler.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/assembler.py) | Codifica somente a forma canonica `sys: N`, com ID decimal sem sinal em 0..1023; rejeita sufixos e uso fora do perfil. |

ABI nova: argumentos em r1/r2/r3, retorno em r0 e erros como errno negativo.
IDs: 0 yield, 1 exit, 2 getpid, 3 input, 4 output, 5 open, 6 read,
7 write, 8 close, 9 remove e 10 rename. Registradores restantes, link e flags
sao preservados pela chamada. SYS desconhecido encerra a tarefa com -38.

**O que nao mudou:** nao foi criada uma nova gramatica C-minus nem substituido
o front-end Flex/Bison. A ampliacao usa as chamadas ja representadas pela IR.

## 4. Gerar e instalar os programas executaveis

**Antes:** a pipeline era orientada a imagem de um programa e nao descrevia um
conjunto de tarefas com bases, comprimentos e dados iniciais independentes.

**Agora:** cada programa e compilado/assemblado com PC local iniciado em zero;
o builder concatena os codigos em uma ROM e registra os limites por PID.

| Onde | O que mudou e como funciona |
|---|---|
| [build.py](D:/LocalVSCodes/cminus_compiler/operating_system/build.py) | Novo build de um a quatro fontes .cm/.ir, front-end via WSL no Windows, geracao em diretorio temporario e validacao de tamanhos/palavras. |
| [assembler.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/assembler.py) | Exporta `text_words` e `data_image` separados; no perfil microOS o codigo emitido nao inclui a secao de dados. |
| [microos_memory.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_memory.v) | ROM de instrucoes, imagem imutavel de dados iniciais e RAM de trabalho separadas; HEX para simulacao e MIF para sintese. |
| [run_microos_rtl.py](D:/LocalVSCodes/cminus_compiler/tools/run_microos_rtl.py) | Gera o projeto de fit usando bases, comprimentos e caminhos de imagens do manifesto. |

Produtos gerados: manifest.json, rom.hex/mif com 4096 palavras, ram.hex/mif
com 1024 palavras e assembly por programa em operating_system/build/.
O manifesto relaciona PID, nome, base/comprimento de codigo, entrada local e
imagem de dados. Desvios e retornos locais nao precisam ser relocados para a
base fisica da ROM.

**Consequencia importante:** criar um arquivo no MicroFS nao instala um
executavel. `run PID` reinicia uma imagem ja instalada. Alterar os programas
da FPGA exige gerar novas imagens e recompilar/programar o hardware.

## 5. Organizar pilhas, dados e contexto por tarefa

**Antes:** nao havia particionamento e contexto de multiplas tarefas no perfil
legado. O codigo era gerado para o mapa de um programa.

**Agora:** enderecos de PC e dados sao locais a cada tarefa. A traducao de dados
e `endereco_fisico = 128 + PID * 224 + endereco_local`, apos validar limites.

| Recurso | Regra nova |
|---|---|
| RAM fisica | 1024 palavras de 32 bits; 0..127 reservadas ao nucleo. |
| Particoes PID 0/1/2/3 | Respectivamente 128..351, 352..575, 576..799 e 800..1023. |
| Memoria local | 0..223 por tarefa; pilha descendente em 0..63, SP inicial 63. |
| Globais/literais | Enderecos locais 64..223; codigo separado da RAM. |
| Contexto | 32 registradores, PC local, link dedicado e flags Z/N. |
| Convencao do compilador | r28 retorno de software, r29 SP, r31 FP. |

| Onde | O que mudou |
|---|---|
| [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py) | Preserva valores .word de globais, corrige offsets de vetores locais na pilha descendente, direciona spills locais ao frame e valida tamanho estatico de frames. |
| [assembler.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/assembler.py) | Limita globais/literais, rejeita .space negativo e valores fora de 32 bits; exige enderecos em registrador para load/store do perfil. |
| [kernel.py](D:/LocalVSCodes/cminus_compiler/operating_system/kernel.py) | Modelo de contexto, traducao e verificacoes de memoria/PC/SP por tarefa. |
| [microos_core.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_core.v) | Implementa essas regras no nucleo sintetizavel, sem permitir wrap silencioso de endereco invalido. |
| [microos_memory.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_memory.v) | Inclui banco de 128 registradores de 32 bits para quatro contextos e memoria sincrona inferivel em blocos. |

START limpa o contexto e restaura a particao a partir da imagem inicial, em vez
de reutilizar dados deixados pela execucao anterior. Limites de endereco nao
equivalem a verificar cada objeto C: um indice errado ainda pode atingir outro
objeto dentro da mesma particao. Nao ha MMU ou fronteira privilegiada.

## 6. Corrigir geracao de codigo sob pressao de registradores

Estas correcoes sao diferentes da simples adicao de syscalls: resolvem defeitos
descobertos durante a integracao e a revisao independente.

| Problema anterior | Alteracao e funcionamento novo | Onde |
|---|---|---|
| Registrador devolvido por spill podia continuar marcado como livre. | Marcar como usado tambem o remove da fila de livres. | [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py), RegisterAllocator. |
| Obter um segundo operando/destino podia derramar o primeiro operando da mesma instrucao. | `pinned_regs` protege operandos ja adquiridos ate concluir o lowering da instrucao IR. | [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py), alocacao e translate_instruction. |
| Uma chamada interna podia consumir argumentos pendentes de uma chamada externa. | `emit_call` usa a quantidade da IR e consome apenas seus ARGs finais, restaurando o prefixo externo. | [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py). |
| Imediatos aritmeticos grandes podiam nao caber no campo da instrucao. | No perfil novo, valores fora de -512..511 passam por registrador/literal. | [codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py) e [assembler.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/assembler.py). |

Regressoes cobrem 23 variaveis com resultado 703, 22 temporarios vivos com
resultado 701 e `os_open(name, input())` preservando os argumentos (64, 1).
As correcoes gerais do alocador e de chamadas tambem afetam o back-end legado;
por isso foram recompilados e executados os dez programas numerados antigos.
Isso nao significa que todo codigo legado produz binarios identicos: o criterio
foi preservar o comportamento esperado dos casos de regressao.

## 7. Escalonar tarefas sem preempcao

**Antes:** um unico PC/banco de registradores executava o programa. Nao existiam
estados independentes de tarefas nem retomada entre contextos.

**Agora:** cada tarefa possui UNUSED, READY, RUNNING, BLOCKED ou TERMINATED.
Na cessao, bloqueio ou termino/falha, o escalonador procura a proxima READY em
round-robin, comecando depois do PID atual. O contexto e bancado por PID.

| Onde | O que mudou |
|---|---|
| [kernel.py](D:/LocalVSCodes/cminus_compiler/operating_system/kernel.py) | Novo modelo executavel Machine, estados/contextos, selecao cooperativa, inicio/reinicio, falhas e comandos de diagnostico. |
| [microos_core.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_core.v) | Novo processador multiciclo com escalonador implementado na logica RTL, em vez de um kernel C-minus carregado na ROM. |

yield avanca o PC e entrega a execucao; getpid retorna o PID sem precisar
bloquear; exit registra o codigo e impede nova execucao ate START. Uma falha
de instrucao/endereco/divisao termina a tarefa responsavel com erro observavel.
O hardware aceita comandos de conclusao mesmo quando todas estao bloqueadas.

**Limite deliberado:** nao existe timer/quantum que interrompa uma tarefa.
Um loop que nao cede, nao bloqueia e nao termina pode monopolizar a CPU.
Na placa o boot deixa tarefas UNUSED; o modo Python as inicia automaticamente.

## 8. Trocar a parada global de IN por bloqueio seletivo

**Antes:** ControlUnit acionava `halt_temporarily_signal` e PC_main parava o PC
ate o sinal de periferico liberar a entrada. Parava a execucao do processador,
nao apenas um processo. O sketch antigo so enviava valores de 0 a 7.

**Agora:** input cria um evento com PID/token/servico/argumentos, deixa somente
a tarefa solicitante BLOCKED e seleciona outra READY. O provider conclui o
pedido com COMPLETE; a tarefa recebe o retorno e volta a ficar pronta.

| Onde | O que mudou |
|---|---|
| [kernel.py](D:/LocalVSCodes/cminus_compiler/operating_system/kernel.py) | Modela eventos pendentes, token e retomada; IN/OUT antigos tambem sao traduzidos em servicos quando usados no perfil novo. |
| [microos_core.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_core.v) | Implementa EVENT/COMPLETE, validacao do token e escolha de outra tarefa no hardware. |
| [services.py](D:/LocalVSCodes/cminus_compiler/operating_system/services.py) | Filas de inteiros/texto por PID, atendimento rotativo de eventos e timeout de entrada de 30 segundos. |

EVENT continua disponivel ate a conclusao correta; token errado nao desbloqueia
a tarefa. O cache do provider conserva um resultado ja executado se houver
incerteza no ACK de COMPLETE, reduzindo repeticao de efeitos como gravacoes.
Os tokens sao de 8 bits: nao oferecem protecao permanente contra replay apos
wrap/reset. E necessario restabelecer sessao conhecida apos desconexao/reset.

**Legado preservado:** ControlUnit.v, PC_main.v e io_module.ino nao foram
reescritos para aparentar que seu protocolo antigo ja possui esse recurso.

## 9. Criar transporte bidirecional Arduino/FPGA

**Antes:** io_module.ino aceitava digitos em serial textual, colocava tres bits
em D2/D3/D4 e pulsava D5. Nao havia transporte geral de comandos, estados,
buffers, CRC e respostas de arquivos.

**Agora:** a ponte nova troca quadros binarios USB/SPI. O Arduino nao interpreta
C-minus, nao escalona processos e nao hospeda o MicroFS.

| Onde | O que mudou e como funciona |
|---|---|
| [microos_bridge.ino](D:/LocalVSCodes/cminus_compiler/operating_system/io_module/microos_bridge/microos_bridge.ino) | Novo sketch UNO: buffers limitados, USB 115200, SPI modo 0 a 125 kHz, D10 CS/D11 MOSI/D12 MISO/D13 SCK, polling e timeout; sem texto de debug no canal binario. |
| [transport.py](D:/LocalVSCodes/cminus_compiler/operating_system/transport.py) | Frame, decoder incremental, CRC16, excecoes e SerialTransport com timeout/retries e acesso serializado. |
| [microos_spi.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_spi.v) | PHY SPI amostrado no clock local, sincronizacao dos sinais externos e transferencia serial. |
| [microos_frame_bridge.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_frame_bridge.v) | Decodifica/valida quadros, gerencia resposta pendente e cache de retry, sem sobrescrever pedido em andamento. |

Quadro: A5 5A, versao, opcode, sequencia, tamanho, payload de ate 48 bytes e
CRC16-CCITT-FALSE little-endian. Transacoes SPI transferem 64 bytes com padding.
Resposta preparada e retirada numa transacao POLL posterior; nao e uma resposta
combinacional instantanea. Comandos incluem STATUS, START, REG_READ, MEM_READ,
MEM_WRITE, EVENT e COMPLETE. Repeticao do ultimo pedido identico usa resposta
em cache; CRC invalido ou comando malformado nao autoriza aplicar mutacoes.

Monitor Serial textual e o sketch antigo nao sao clientes desse protocolo.
Falhas de transporte retornam erro/timeout, sem uma espera infinita silenciosa.

## 10. Oferecer console e diagnostico ao usuario

**Antes:** a interface Arduino era entrada manual de um digito; nao existia uma
shell integrada para tarefas, memoria, registradores e arquivos.

**Agora:** o terminal Python usa o mesmo contrato de comandos com o modelo ou,
com `--port`, atraves do UNO. Uma thread atende execucao/servicos enquanto a
shell recebe comandos; locks serializam as requisicoes compartilhadas.

| Onde | O que mudou |
|---|---|
| [console.py](D:/LocalVSCodes/cminus_compiler/operating_system/console.py) | Novos Runtime/Shell, modo interativo e roteiro --script, selecao de manifesto/disco/porta, validacao de entradas e apresentacao de erros. |
| [services.py](D:/LocalVSCodes/cminus_compiler/operating_system/services.py) | Converte eventos em entrada/saida numerica e bytes; le/escreve buffers da tarefa por comandos limitados a dez palavras por quadro. |
| [console-demo.txt](D:/LocalVSCodes/cminus_compiler/operating_system/programs/console-demo.txt) | Roteiro reproduzivel com espera, ps, entrada -17, arquivos, fsck, regs e mem. |

Comandos: ps, run, send, text, regs, mem, poke, ls, cat, write, rm, mv, fsck,
mount, format, wait e quit. Escrita de memoria so e aceita em tarefa bloqueada,
inativa ou terminada. Ler tarefa ativa mostra um estado em movimento; varias
leituras nao sao um snapshot atomico.

O runtime libera descritores/filas de tarefas UNUSED ou TERMINATED inclusive
em reinicio rapido/reset. Volume invalido nao impede consultar CPU. Erros NACK
e de protocolo sao apresentados como erros de operacao, sem exigir fechar a
interface. errno do host Windows e normalizado para os valores da ABI alvo.

## 11. Simular HD persistente e sistema de arquivos

**Antes:** o projeto nao tinha o caminho integrado de armazenamento persistente
com chamadas de programa, console e tratamento de erros entregue nesta versao.
Os planejamentos que propunham SD nao comprovavam um backend implementado.

**Agora:** o provider no PC mantem MicroFS em uma imagem de disco com blocos de
64 bytes; configuracao padrao de 256 blocos e 16 arquivos. A FPGA solicita
servicos, mas nao executa o codigo Python do sistema de arquivos.

| Onde | O que mudou e como funciona |
|---|---|
| [disk.py](D:/LocalVSCodes/cminus_compiler/operating_system/storage/disk.py) | FileBlockDevice com leitura/escrita por bloco ou dezesseis palavras, geometria validada e persistencia de imagem via arquivo temporario, fsync e os.replace. |
| [microfs.py](D:/LocalVSCodes/cminus_compiler/operating_system/storage/microfs.py) | Formato v1, diretorio com checksum, extents contiguos, format/mount/list/read/write/rename/remove/fsck/flush; valida metadados e limites. |
| [errors.py](D:/LocalVSCodes/cminus_compiler/operating_system/storage/errors.py) | FSError e codigos negativos para espaco, nomes, existencia, argumentos e I/O. |
| [__init__.py](D:/LocalVSCodes/cminus_compiler/operating_system/storage/__init__.py) | API de importacao do pacote de armazenamento. |
| [services.py](D:/LocalVSCodes/cminus_compiler/operating_system/services.py) | Traduz os_open/read/write/close/remove/rename para operacoes persistentes e gerencia descritores/offsets por PID. |

FD 0/1 sao console; FD 2/3 sao as duas vagas de arquivo de cada tarefa. Modos:
0 leitura, 1 criar/truncar, 2 append. Leitores podem compartilhar arquivo sem
escritor; escrita exige exclusividade. Arquivo aberto nao pode ser removido
ou renomeado. Buffers usam um byte por palavra de 32 bits; nomes de programas
limitam-se a 16 bytes ASCII, enquanto o backend suporta ate 31.

Em vez de sobrescrever metadados parciais, as operacoes publicam snapshots
completos. fsck detecta inconsistencias; nao repara nem formata automaticamente.
Falha de I/O exige tratar o erro e, quando indicado, remontar. Nao ha FAT,
backend SD, escritores simultaneos de varios processos do PC ou garantia de
recuperacao de energia superior a oferecida pelo sistema de arquivos do host.

## 12. Integrar um nucleo que caiba na FPGA domestica

**Antes:** o perfil home continha o datapath legado; sua entrada e seus clocks
nao implementavam o novo contrato de tarefas e transporte.

**Agora:** o projeto MicroOS usa um nucleo multiciclo com clock local de 50 MHz,
memorias sincronas e operacoes sequenciais para caber no EP4CE6.

| Onde | O que mudou |
|---|---|
| [microos_core.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_core.v) | Execucao, verificacoes, contexto bancado, escalonador e interface de comandos; respostas e acessos sao serializados para economizar logica. |
| [microos_divider.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_divider.v) | Divisor iterativo em vez de um grande divisor combinacional; divisao por zero e tratada pelo core. |
| [microos_memory.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/microos_memory.v) | RAM/ROM e banco de registradores inferidos em recursos de memoria. |
| [MicroOS.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/MicroOS.v) | Novo top: reset sincronizado, ponte/core, display multiplexado hexadecimal e LED de commit; MISO fisico tri-state com CS inativo. |
| [MicroOS.qsf](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/MicroOS.qsf) | Dispositivo EP4CE6, fontes, pinos onboard, otimizacao de area, identificacao de sincronizadores e quatro portas SPI virtuais. |
| [MicroOS.sdc](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/MicroOS.sdc) | Clock de 20 ns e exclusoes explicitas dos caminhos externos nao qualificados pelo ensaio virtual. |

Durante o fit, PC/link internos foram reduzidos a 13 bits depois de validar
alvos de 32 bits; os 32 registradores arquiteturais continuaram completos.
Codigos de termino e argumentos pendentes aproveitam palavras reservadas de
RAM. Isso reduz flip-flops, sem mudar a interface publica de diagnostico.

Resultado registrado: 6102/6272 LEs (97%), 3275 registradores,
200704/276480 bits de memoria (73%) e 6/30 multiplicadores de 9 bits. Folgas
minimas de setup 3.826 ns e hold 0.186 ns; quatro cadeias sincronizadoras
reconhecidas. Restam warnings documentados; nao se trata de um build sem avisos.

**Cuidado:** `VIRTUAL_SPI=1` e perfil de fit, nao de montagem. A versao fisica
precisa de VIRTUAL_SPI=0, GPIOs verificados, novas restricoes/fit/timing e teste
eletrico. O SOF virtual nao deve ser gravado na placa.

## 13. Demonstrar funcionamento com programas pequenos

**Antes:** exemplos antigos exercitavam o compilador/processador, mas nao
provavam troca de tarefas, bloqueio seletivo e arquivos do novo sistema.

| Novo arquivo | Papel na demonstracao |
|---|---|
| [counter1.cm](D:/LocalVSCodes/cminus_compiler/operating_system/programs/counter1.cm) | Produz 1,2,3,4 com yield entre iteracoes. |
| [counter2.cm](D:/LocalVSCodes/cminus_compiler/operating_system/programs/counter2.cm) | Produz 101,102,103,104, permitindo observar alternancia e contexto separado. |
| [inputworker.cm](D:/LocalVSCodes/cminus_compiler/operating_system/programs/inputworker.cm) | Aguarda input e mostra o valor recebido e seu PID; fica bloqueado enquanto os pares avancam. |
| [filedemo.cm](D:/LocalVSCodes/cminus_compiler/operating_system/programs/filedemo.cm) | Cria demo, grava bytes 65/66/10, fecha, reabre e le o conteudo. |
| [initialized.ir](D:/LocalVSCodes/cminus_compiler/operating_system/programs/initialized.ir) | Fixture de globais inicializados/literais e restauracao de dados em reinicio. |
| [verify.py](D:/LocalVSCodes/cminus_compiler/operating_system/verify.py) | Orquestra aceite com os programas compilados, compara saidas, bloqueio, yields e persistencia apos remontagem; usa disco temporario. |

O aceite registrado executou 280 passos, yields alternados entre PID 0/1,
entrada -17 para PID 2, quatro codigos de termino zero e arquivo persistido
com hexadecimal 41420a. Isso demonstra esses cenarios, nao que programas
arbitrarios jamais possam travar ou corromper seus proprios dados.

## 14. Criar verificacoes reproduziveis e comparacao modelo/RTL

**Antes:** nao havia a suite integrada do contrato microOS. Testes legados
continuam relevantes, mas nao substituem testar a nova arquitetura.

| Onde | Cobertura adicionada |
|---|---|
| [test_build.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_build.py) | SYS/perfis, compilacao real, globais, vetores, limites, spills, chamadas aninhadas e recompilacao dos dez programas legados. |
| [test_kernel.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_kernel.py) | Estados, contexto, cooperacao, falhas, comandos, memoria e conclusoes de I/O. |
| [test_services.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_services.py) | Descritores, buffers, nomes, concorrencia de arquivos, timeout e retries de COMPLETE. |
| [test_storage.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_storage.py) | Persistencia, remontagem, checksum, limites e falhas de escrita/metadados. |
| [test_transport.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_transport.py) | Codec, CRC, fragmentacao, limites, resposta, timeout e retransmissao. |
| [test_console.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_console.py) | Volume corrompido com diagnostico CPU utilizavel, erros de hardware e limpeza de handles no reinicio/reset. |
| [test_acceptance.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/test_acceptance.py) | Cenario de aceite integrado do modelo/servicos/disco. |
| [tests/__init__.py](D:/LocalVSCodes/cminus_compiler/operating_system/tests/__init__.py) | Estrutura do pacote de testes. |
| [microos_core_tb.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/tests/microos_core_tb.v) | Bench do nucleo com efeitos/instrucoes e observacao de estado para comparar com Python. |
| [microos_spi_tb.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/tests/microos_spi_tb.v) | SPI negativo/mock, integracao de comandos e quatro programas reais via EVENT/COMPLETE. |
| [microos_wrapper_tb.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/tests/microos_wrapper_tb.v) | Reset, display/LED e liberacao eletrica simulada de MISO com VIRTUAL_SPI=0. |
| [run_microos_rtl.py](D:/LocalVSCodes/cminus_compiler/tools/run_microos_rtl.py) | Automatiza ModelSim, compara efeitos/flags/contexto/RAM/eventos e opcionalmente compila no Quartus. |
| [run_microos_spi_tests.py](D:/LocalVSCodes/cminus_compiler/tools/run_microos_spi_tests.py) | Gera vetores/bench e snapshot de fontes em diretorio isolado; executa ensaios SPI e sintese opcional. |

Resultados registrados em 2026-10-13, nao reexecutados apenas para escrever
este relatorio:

| Ensaio | Resultado e alcance |
|---|---|
| Suite Python | 103 testes aprovados; repeticao final em 23.795 s. |
| Assembler legado | assembler_regressions.py aprovado. |
| Analise C-minus | Seis casos PASS; verificacao VPP opcional ausente/skip. |
| Equivalencia ModelSim/Python | Cinco imagens: directed, faults, division, localPC e demos; compara 140 palavras de contexto e 896 de RAM, alem dos efeitos. |
| SPI | Mock com 49 transacoes e E2E com 306 transacoes/105 comandos; 19 conclusoes, 46 retries em cache e 20 tokens rejeitados. |
| Firmware UNO | Compilado: 3024 bytes de flash, 386/2048 bytes de RAM global; nao houve upload. |
| Fit EP4CE6 | Aprovado com portas SPI virtuais; nao e validacao fisica. |
| Deteccao fisica | USB-Blaster nao detectado, erro 213013; nenhum UNO identificado nas portas consultadas. |

O E2E RTL usa provider deterministico de bench. A persistencia do provider
real e verificada em Python; nao foi demonstrado um ensaio conjunto com UNO,
cabos, conversores e FPGA real. Todos os detalhes estao em
[VALIDATION.md](D:/LocalVSCodes/cminus_compiler/operating_system/VALIDATION.md).

## 15. Documentar montagem, decisoes e produtos gerados

**Antes:** a documentacao existente misturava evidencia historica e propostas
de desenvolvimento. Uma proposta de SD/kernel nao descrevia automaticamente
o comportamento entregue.

**Agora:** contrato, uso, resultados e guia de montagem identificam o perfil
implementado e separam fatos comprovados de pendencias fisicas.

| Onde | O que foi acrescentado/atualizado |
|---|---|
| [README do microOS](D:/LocalVSCodes/cminus_compiler/operating_system/README.md) | Build, terminal, programas, chamadas, verificacoes e limites reais. |
| [VALIDATION.md](D:/LocalVSCodes/cminus_compiler/operating_system/VALIDATION.md) | Evidencias executadas, uso de recursos e pendencias, sem alegar teste fisico. |
| [README do SO](D:/LocalVSCodes/cminus_compiler/reports/sistema-operacional/README.md) | Liga a implementacao atual aos guias e distingue a proposta anterior de SD/MicroFS no nucleo. |
| [equipe-agentes.md](D:/LocalVSCodes/cminus_compiler/reports/sistema-operacional/planejamento/equipe-agentes.md) | Registra inicio da execucao, contratos, divisoes de responsabilidade e perfis de hardware. |
| [guia-hardware.md](D:/LocalVSCodes/cminus_compiler/reports/sistema-operacional/planejamento/guia-hardware.md) | Guia final com diagramas, sinais UNO/SPI, conversao de tensao, alimentacao, programacao, reset, diagnostico e conectores pendentes. |
| [README da entrada antiga](D:/LocalVSCodes/cminus_compiler/operating_system/io_module/README.md) | Ponteiro para o guia e aviso de que numero de pino do chip nao e posicao de header. |
| [.gitignore](D:/LocalVSCodes/cminus_compiler/.gitignore) | Acrescimos do microOS ignoram imagens/caches gerados e liberam os novos fontes de hardware; regras preexistentes nao sao atribuidas a esta entrega. |
| [architecture.md](D:/LocalVSCodes/cminus_compiler/.agents/skills/02-cminus-compiler-development/references/architecture.md) | Referencia atualizada para builder, perfil, contexto e provider externo. |
| [verification.md](D:/LocalVSCodes/cminus_compiler/.agents/skills/02-cminus-compiler-development/references/verification.md) | Comandos de verificacao do perfil microOS e distincao entre simular e testar placa. |
| [isa.md](D:/LocalVSCodes/cminus_compiler/.agents/skills/02-cminus-compiler-development/references/isa.md) | Contrato da instrucao SYS opt-in e compatibilidade com o legado. |
| [rz301-board.md](D:/LocalVSCodes/cminus_compiler/.agents/skills/01-home-testing-fpga/references/rz301-board.md) | Referencia do perfil domestico, limites do fit virtual e necessidade de confirmar GPIOs reais. |
| [02-microos-cooperativo.md](D:/LocalVSCodes/cminus_compiler/.agents/tasks/02-microos-cooperativo.md) | Memoria persistente com decisoes, verificacoes e proximo passo fisico; tarefa continua active. |
| [INDEX.md](D:/LocalVSCodes/cminus_compiler/.agents/tasks/INDEX.md) | Entrada para localizar a tarefa persistente. |

Imagens HEX/MIF, manifesto, logs de ModelSim/Quartus, bibliotecas de simulacao
e ferramentas baixadas sao produtos regeneraveis, nao substitutos dos fontes.
Nao foram criados commits ou PRs. A separacao de contextos dos agentes ocorreu
por subtarefas com escopo de arquivos, seguida de integracao/revisao; nao
significa que existam nove processos/agentes de IA dentro do produto final.

## 16. Resumo do que o usuario passa a poder fazer

| Necessidade | Antes | Depois |
|---|---|---|
| Alternar programas | Execucao de um programa, sem estados por tarefa. | Ate quatro imagens instaladas alternam por yield/bloqueio/termino. |
| Esperar entrada | IN paralisa a execucao legada ate submit. | Tarefa solicitante bloqueia; outras READY continuam. |
| Preservar contexto | Um estado de CPU. | Registradores/PC/link/flags separados e RAM particionada. |
| Conversar com o sistema | Digito 0..7 no sketch antigo. | Shell com processos, inteiros/texto, memoria, registradores e arquivos. |
| Guardar arquivos | Sem caminho persistente integrado deste perfil. | MicroFS em disco simulado no PC, com remontagem e verificacao. |
| Adicionar executavel | Imagem do programa na pipeline antiga. | Build de imagens estaticas e novo hardware; nao basta copiar arquivo. |
| Detectar erros | Sem o conjunto de validacoes do novo perfil. | Erros de limites/instrucao/I/O observaveis e regressoes automatizadas. |
| Funcionar sem PC | Nao foi estabelecido como criterio comprovado. | Continua dependendo do PC para console/arquivos; nao e standalone. |

Comandos de entrada, na raiz do repositorio:

```powershell
python -B -m operating_system.build
python -B -m operating_system.verify --report operating_system/build/acceptance.json
python -B -m operating_system.console
```

**Pendencia final:** identificar revisao/conectores da RZ301, mapear os quatro
GPIOs SPI, conferir conversores e alimentacao, criar revisao Quartus fisica,
repetir fit/timing externo e executar o guia de bancada. Nao foi prometida
preempcao, isolamento forte, carregamento dinamico, backend SD ou protecao
absoluta contra programas incorretos. O resultado validado ate aqui e de
software, simulacao RTL e fit interno virtual, nao de funcionamento em placa.
