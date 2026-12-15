# Correcao: SO executado em C-minus na FPGA

Implementacao: 2026-10-14; fechamento de timing: 2026-10-15.
Este documento complementa o log historico de alteracoes:
a primeira implementacao nao atendia a disciplina porque escalonava no RTL e
mantinha o filesystem no PC. Ela nao foi simplesmente declarada como kernel C.
A arquitetura foi corrigida com novo alvo do compilador e kernel executavel.

## 1. Levar a politica do SO para codigo compilado

**Antes:** microos_core.v escolhia processos; kernel.py reproduzia essa politica.
services.py e storage/ implementavam servicos reais no PC.

**Agora:** [kernel.cm](D:/LocalVSCodes/cminus_compiler/operating_system/target/kernel.cm)
implementa PCBs/estados, round-robin cooperativo, bloqueio, resposta de I/O,
locks, metadados, abertura/leitura/escrita/fechamento/rename/remove e menu.
As tres funcoes de tarefa e o kernel sao compilados juntos para uma ROM.
Nao existe scheduler Python ou de hardware por tras desse perfil.

## 2. Tornar a linguagem capaz de acessar os mecanismos

**Antes:** yield/input/arquivos viravam SYS do prototipo, sem passar por kernel C.

**Agora:** yield/input/output sao chamadas C-minus normais. Cinco intrinsecos
limitados oferecem troca de contexto, tentativa de TX, leitura RX, consulta
de disponibilidade e endereco de entrada de tarefa estatica. O compilador
usa CMINUS_SOFTWARE_OS=1 e software_os=True, separadamente do perfil rejeitado.

Arquivos alterados: [symbol_table.c](D:/LocalVSCodes/cminus_compiler/compiler/src/symbol_table.c),
[semantic.c](D:/LocalVSCodes/cminus_compiler/compiler/src/semantic.c),
[codegen.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/codegen.py),
[constants.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/constants.py) e
[assembler.py](D:/LocalVSCodes/cminus_compiler/compiler/codegen/assembler.py).
Foram corrigidos globais antes de desvios, preservacao em chamadas e
enderecos de literais acima de511. AVAIL separa RX vazio de dado real -1.

O novo [build.py](D:/LocalVSCodes/cminus_compiler/operating_system/target/build.py)
concatena fontes, usa o front-end existente e exporta ROM/RAM/manifesto.
Medicao:3996/4096 palavras ROM e548/1024 dados estaticos; RAM total2048x32.

## 3. Estender o processador original sem um scheduler novo

**Antes:** o prototipo substituia o caminho de execucao pelo microos_core.v.

**Agora:** [integrated.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/integrated.v)
continua sendo o datapath original, com SOFTWARE_OS opt-in. Permanecem ALU,
formatos basicos de instrucao,32 registradores, branches e convencao de chamada.
PC_main/registerBank/CPSR/CPSRegister receberam portas de transferencia;
InstructionMemory/DataMemory receberam parametros de imagem/largura/profundidade.
Defaults legados e perfil universitario nao foram convertidos automaticamente.

Para fechar o timing, DIV no perfil do SO ganhou unidade iterativa em
software_os_divider.v; ALUControl/alu selecionam seu resultado sem mudar a ISA.
PC/flags esperam o commit da instrucao, sem preempcao. STORE e branch bypassam
o mux da ALU somente onde sua semantica original e repassar Rh/operand2.
registerBank compartilha o mux Rh com a leitura de contexto, reduzindo area.
Essas mudancas preservam os caminhos legados com SOFTWARE_OS=0.

[software_os_extensions.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/software_os_extensions.v)
salva/restaura35 palavras no endereco escolhido pelo kernel; nao conhece filas
nem escolhe PID. RX/TX/AVAIL sao nao bloqueantes.
[software_os_spi.v](D:/LocalVSCodes/cminus_compiler/processor/Processor_home_testing/modules/software_os_spi.v)
fornece o enlace de palavras com CRC/ACK/SEQ. SoftwareOS.v/qpf/qsf/sdc formam
o novo perfil domestico, sem trocar o alvo pelo EP4CE115 para ocultar recursos.

## 4. Levar o modulo de perifericos para o UNO

**Antes:** UNO era ponte para um provider PC que precisava permanecer aberto.

**Agora:** [software_os_io.ino](D:/LocalVSCodes/cminus_compiler/operating_system/io_module/software_os_io/software_os_io.ino)
atende serial e blocos EEPROM. A EEPROM tem sete blocos logicos64bytes com
dois bancos redundantes; a politica de nomes/arquivos fica exclusivamente em C.
Firmware compilado para UNO:6560 bytes flash,1078 bytes SRAM estatica.
O [terminal.py](D:/LocalVSCodes/cminus_compiler/operating_system/target/terminal.py)
no PC apenas encaminha texto; pode ser substituido por monitor serial comum.

## 5. Demonstrar que e o kernel C-minus que funciona

[model.py](D:/LocalVSCodes/cminus_compiler/operating_system/target/model.py) agora
modela uma CPU com instrucoes e periferico de bancada, sem tabela de processos
ou algoritmo de escalonamento Python. [verify.py](D:/LocalVSCodes/cminus_compiler/operating_system/target/verify.py)
executa a ROM compilada e testa bloqueio, contexto, arquivos, reboot, formatacao
explicita e entrada -1 sem perda do stream.

run_software_os_kernel.py executa a mesma ROM em integrated.v via ModelSim;
run_software_os_rtl.py testa mecanismos, top/legado e fit;
run_software_os_spi.py testa o enlace. As suites ficam em target/test_build.py,
target/tests/ e nos benches software_os_*_tb.v do projeto home.

Foram executados43 testes novos e103 regressoes anteriores com sucesso, alem
do kernel em ModelSim com118 transferencias de contexto e persistencia entre
dois boots. A EEPROM e o SPI tambem possuem testes independentes. Nao houve
ensaio fisico nem upload. Fit/timing deve ser consultado no registro atual,
nao inferido dos testes ou do prototipo anterior.

Fechamento15/10: fit EP4CE6 com3457/6272 LEs(55%) e196608/276480 bits de
memoria(71%); setupmin0.058ns, holdmin0.166ns, CPU/base auditados. Foram
necessarios DIV iterativo e bypass de operandos, nao relaxamento artificial
das restricoes. A menor margem e pequena e exige revalidacao na pinagem real.

## 6. Limites reais e documentos atuais

Este baseline tem tres tarefas, menu numerico, quatro arquivos64bytes, nomes
de sete caracteres e um handle/PID. Nao e a shell ampla Python anterior
rodando em C, nem possui loader, preempcao, MMU ou isolamento arbitrario.
Disco e pequeno; atomicidade de bloco nao garante atomicidade de arquivo.
Resposta perdida apos request aceito pode manter a tarefa bloqueada.

Estado e comandos: [README](D:/LocalVSCodes/cminus_compiler/operating_system/target/README.md).
API: [KERNEL.md](D:/LocalVSCodes/cminus_compiler/operating_system/target/KERNEL.md).
Resultados/fit: [VALIDATION.md](D:/LocalVSCodes/cminus_compiler/operating_system/target/VALIDATION.md).
Montagem: [HARDWARE.md](D:/LocalVSCodes/cminus_compiler/operating_system/target/HARDWARE.md).

## 7. Unificar os guias de operacao e fiacao (2026-10-16)

**Antes:** mesmo com avisos sobre a arquitetura rejeitada, entradas de uso
ainda continham comandos do console Python/ponte binaria e a ligacao paralela
D2..D5, o que podia levar ao sketch ou projeto Quartus errado.

**Agora:** `operating_system/README.md`, `io_module/README.md`, o indice de
relatorios e `planejamento/guia-hardware.md` encaminham ao perfil SoftwareOS.
Seus textos anteriores foram preservados em arquivos `*-historico.md`.
Contratos/resultados do prototipo e o plano de equipe receberam avisos de
contexto. Os PDFs/planejamentos historicos nao foram reescritos como se fossem
evidencia da implementacao atual.

Novo [USAGE.md](../../../operating_system/target/USAGE.md): build, upload do UNO,
terminal, reset coordenado, menu numerico e teste de persistencia. Atualizados
README/IO/KERNEL do alvo com os mesmos caminhos. [HARDWARE.md](../../../operating_system/target/HARDWARE.md)
agora discrimina cada fio e sua direcao, conversao, alimentacao, habilitacao
dos buffers, selecao de projeto e pendencias de conector. A foto OMDAZZ enviada
foi inspecionada, sem atribuir a ela um pinout ou modelo de chip ilegivel.

Nenhum RTL, firmware ou kernel foi alterado nesta revisao documental. A
numeracao fisica dos headers e a validacao eletrica continuam pendentes;
o QSF SPI permanece virtual. Nao houve upload nem ensaio das placas.

## 8. Preparar a imagem da placa fotografada (2026-11-02)

**Antes:** havia apenas o baseline SoftwareOS EP4CE6 com SPI virtual; gerar
o kernel C-minus nao produzia uma imagem com GPIOs para a EP4CE10 real.

**Agora:** novos SoftwareOS_EP4CE10.qpf/qsf em Processor_home_testing usam o
mesmo RTL, dispositivo EP4CE10E22C8, CS11/MOSI7/SCK2/MISO3, VIRTUAL_SPI=0 e
os MIFs do kernel. Baseline virtual e projeto universitario nao foram alterados.
Quartus gerou SoftwareOS_EP4CE10.sof com fit e timing interno aprovados:
34%LEs,46%memoria, setupmin0.551ns e holdmin0.166ns,0erros/12avisos.

Novo target/PASSO_A_PASSO_WSL.md ensina verificar, compilar e selecionar o SOF
no Programmer, com pausa para revisar a montagem antes deStart. Guias de
uso/hardware, estado de validacao e referencia da placa foram sincronizados.
Usuario forneceu log de upload UNO COM9 concluido; nao houve gravacao FPGA
pelo agente. I/O externo ainda esta excluido no SDC: nao alegar certificacao
de divisores/cabos ou teste fisico FPGA-UNO a partir do fit.

## 9. Distinguir USB silencioso de retorno SPI invalido (2026-11-02)

**Antes:** software_os_io.ino so imprimia ao receber requests do SO. Monitor
vazio nao distinguia porta/firmware incorretos de ausencia de frames da FPGA.

**Agora:** BOOT independente da FPGA e STATUS a cada2s com contadores de
frames recebidos e amostra de bytes. Mudanca restrita ao firmware e sua
verificacao em target/tests/test_io_protocol.py; nenhum frame, opcode ou
comando de filesystem foi mudado. STATUS respeita espacoUART e nao consome
INPUT. Roteiro WSL/IO/HARDWARE descrevem teste do UNO isolado antes de SPI.

Doze testes de firmware e44 do alvo passaram. AVR:6992flash/1088SRAM.
O usuario precisa recarregar o sketch; o agente so compilou/testou com shims.
A origem do monitor vazio continua em investigacao, sem atribuir causa fisica.

## 10. Medir niveis sem confundir a media dos pulsos

**Antes:** o firmware SPI alternava os pinos; uma leitura de tensao continua
no multimetro podia indicar a media, nao o nivel alto que deveria ser testado.

**Agora:** sketch separado io_module/voltage_check mantem D10/D11/D13altos
ou baixos para medir A/B dos divisores, com FPGA desconectada. Nao usa SPI,
EEPROM ou kernel, e deve ser substituido por software_os_io apos a medicao.
O roteiro WSL e a memoria registram os testes informados pelo usuario, sem
atribuir ao agente ensaios fisicos. Sketch compilado para UNO:2056flash/190SRAM;
tensoes e diagnostico final da falha ainda pendentes.

## 11. Separar resultados das tarefas de diagnosticos do enlace (2026-11-02)

**Antes:** o Arduino imprimia STATUS a cada2s, mesmo com todos os frames
validos. A contagem de polls SPI se misturava aos INPUT/OUTPUT das tarefas.

**Agora:** em operating_system/io_module/software_os_io/software_os_io.ino,
o estado do enlace e comparado a cada janela de2s. O firmware imprime uma
vez WARN SPI_BAD ao observar mistura de frames validos/rejeitados, uma vez
WARN SPI_NO_VALID quando todos sao rejeitados e INFO SPI_RECOVERED quando
volta a uma janela inteiramente valida. O mesmo estado nao repete mensagens,
mesmo que a contagem oscile. BOOT, INPUT e OUTPUT continuam no USB serial.
Falta de espaco UART adia o aviso; janela vazia nao declara recuperacao.

Em target/tests/test_io_protocol.py foram atualizadas as expectativas dos
diagnosticos e adicionados testes de silencio, transicoes e recuperacao,
mantendo verificacoes de INPUT/OUTPUT, saturacao e UART cheio. O enum fica
fora de Device para o pre-processador do Arduino nao duplicar seus metodos.
Os guias IO, USAGE, HARDWARE, PASSO_A_PASSO_WSL e io_module/README descrevem
o novo comportamento; VALIDATION e a memoria registram resultados e limites.

Suite WSL:46 testes PASS,14 do firmware. Compilacao real AVR UNO passou:
7090bytesflash/1089bytesSRAM. Nao houve upload dessa versao pelo agente;
somente o UNO precisa receber o sketch atualizado, sem recompilar FPGA.
O trace fisico anterior mostra PIDs0/1 avancando com INPUT2 pendente e
enlace sem rejeicoes nas janelas registradas. Mount/demo=-5 ainda exige
validar o volume;700 e o marcador do menu. Persistencia fisica segue pendente.

## 12. Interpretar comandos e editar arquivos dentro da FPGA (2026-11-02)

**Antes:** a tarefa2 aceitava numeros para uma demo fixa de arquivo e consultas.
O Arduino so recebia inteiros. O planejamento inicial previa reconhecer nomes
no UNO, mas a orientacao atual do usuario determina interpretacao no C-minus.

**Agora:** target/shell.cm implementa parsing de comandos e argumentos, ls,
cat, rm, cp, mv, editor nano por linhas, ps, pwd, cd da raiz, mount, format,
exit e inspecao limitada mem/regs. Politicas, confirmacoes e erros executam
nas instrucoes C-minus. O editor conserva o buffer apos falha ao salvar;
cancelar nao grava. cp confirma sobrescrita e mv recusa destino existente.
cd nao inventa diretorios; nano nao e o aplicativo GNU/ANSI. Nao ha loader.

target/kernel.cm passou a ser o nucleo comum; demo.cm preserva a tarefa
numerica e scheduler.cm contem inicializacao/main. target/build.py seleciona
as fontes em ordem, com --console shell e imagens em build-shell. A demo
mantem build e ROM4096. Imagens finais: shell8032/8192,981/1024dados;
demo4068/4096,742/1024dados. Nao mudou ISA ou preempcao.

## 13. Transportar texto sem delegar decisoes do SO ao Arduino

**Antes:** somente INPUT/OUTPUT inteiros e disco bruto. **Agora:**
io_module/software_os_io/software_os_io.ino atende leitura de linha, escrita
de ate32bytes, consulta de versao e captura com prompt atomico. Nao conhece
ls/rm/nano nem manipula nomes. target/model.py espelha apenas esse periferico
de bancada; nao interpreta comandos. SHELL_CONTRACT.md fecha limites e opcodes.

A revisao encontrou a corrida entre mostrar prompt e armar captura. op9 arma
antes de mostrar os bytes e responde ocupado se outra entrada possui o terminal,
sem segurar o transporte esperando uma pessoa. A shell cede CPU e repete apos
esse erro explicito. Firmware antigo e detectado antes de enviar texto.
test_io_protocol.py exercita o sketch real, UART cheio, FIFO, entrada imediata,
overflow e payload invalido, alem dos testes anteriores de EEPROM/CRC.

## 14. Preservar dados de E/S entre tarefas e integrar a imagem fisica

**Antes:** READBLOCK e READLINE compartilhavam buffer unico e podiam sobrescrever
dados antes de o PID solicitante retomar. **Agora:** kernel.cm recebe em
rxdata192,64palavras porPID, separado de blockdataTX. A shell usa somente a
regiaoPID2 para sua linha. test_kernel.py reproduz tres leitores concorrentes;
test_shell.py executa comandos compilados, erros, persistencia e verifica as
particoes de pilha observadas, sem prometer protecao de hardware.

Novo tools/run_software_os_shell.py e tests/software_os_shell_tb.v comparam
os179bytes de console e448bytes de disco entre modelo de instrucoes e RTL,
com14linhas de entrada, pares progredindo durante espera e operacoes de arquivos.
SoftwareOS.v ganhou parametro ROM_ADDR_WIDTH com default12 preservado.
SoftwareOS_Shell_EP4CE10.qpf/qsf seleciona13(ROM8192) no mesmo processador e P1.
Auto Fit inicial falhou setup em0.125ns; STANDARD FIT passou sem alterar SDC,
ISA ou clock. Fit e timing nao substituem o ensaio da shell nas placas.

## 15. Registrar a prova fisica e orientar o proximo ensaio

O usuario forneceu formatacao0, escrita1 e recuperacao apos reinicio com
saidas0,1,65,1,700. Registro em evidencias/2026-11-02-persistencia-fisica.md,
com origem e limites explicitos. Nao houve ensaio fisico pelo agente nem
comprovacao de desligamento completo. SHELL.md orienta carregar ambas as
pontas e iniciar por ls/cat demo, preservando a EEPROM ja testada. README,
USAGE, HARDWARE, IO, KERNEL, roteiroWSL, contratos e referencias das skills
encaminham a interface nova sem misturar SOFs com a demo numerica.

Validacao final desta entrega:71testesWSLPASS;28casos do sketch,9 da shell;
AVR7728flash/1095SRAM; ModelSim shell/modelo179bytesconsole e448bytesdisco
iguais; demo numerica atual em2bootsPASS; PHYregressaoPASS. Quartus0erros,
12avisos,3454LEs/327680bitsRAM, setupmin0.321ns/CPU2.024ns, holdmin0.165ns,
auditoria de clocksPASS. Verificados108links locais em15documentos.
Nenhum upload/ensaiofisico da shell foi executado pelo agente.

## 16. Preservar a versao cooperativa antes da preempcao

**Antes:** o funcionamento aprovado estava no worktree com muitas alteracoes
locais, alem de imagens geradas e ferramentas ignoradas pelo Git. Um commit
isolado nao representaria essa versao inteira. **Agora:** existe checkpoint
verificado em `D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_205147_shell-cooperativa-validada/`:
`workspace.zip`, `manifest.json` e instrucoes de retorno em `README.md`.
9685 arquivos,436858818 bytes ZIP; todos os hashes das entradas conferidos.
Inclui Git/alteracoes locais/imagens/ferramentas, sem acessar reference/ e sem
locks temporarios Quartus. Nao captura EEPROM fisica ou estado vivo da FPGA.

O trabalho novo esta no ramo `codex/microos-preemptivo`, sem descartar mudancas
anteriores. `operating_system/target/` e o sketch `software_os_io` permanecem
como perfil cooperativo. O novo esta em `operating_system/preempt/` e usa
outro projeto/sketch. `.gitignore` permite versionar PreemptOS*.v/qpf/qsf e
ignora as imagens geradas em preempt/build. Nenhuma limpeza de codigo legado
ou remocao de fontes existentes foi feita nesta etapa.

O teste `operating_system/target/test_build.py` apenas passou a reconhecer o
conjunto ampliado de intrinsecos do compilador. Kernel, shell, demo,
scheduler e firmware cooperativos foram comparados byte a byte com o ZIP:
permanecem iguais. Isso preserva uma opcao concreta de retorno.

## 17. Armazenar dez programas nativos e carrega-los na FPGA

**Antes:** as funcoes de tarefa faziam parte de uma ROM unica com o kernel;
um arquivo criado na EEPROM nao era programa executavel. **Agora:**
`operating_system/preempt/programs.py` compila as dez fontes canonicas de
`compiler/docs/input/cminus/01_...txt` ate `10_...txt`, incluindo wrappers
C-minus para input/output/fork/yield e entrada task0. Gera `catalog.h` e
`manifest.json` em `io_module/preempt_os_io/`, com codigo, dados iniciais,
entry PC, tamanho, nome, hashes das fontes e soma32 das instrucoes.

`preempt_os_io.ino` le palavras32bits desse catalogo PROGMEM pelas novas
operacoes CODE10/HEADER11/DATA12. Arduino nao interpreta C-minus nem comandos
da shell. EEPROM segue sendo o disco bruto, separado da flash de programas.
`preempt/process.cm` valida o header, inicializa dados/contexto, busca chunks
de32 instrucoes, instala o cache executavel e verifica checksum antes de
liberar a execucao. O destino e um cache nativo512palavras, PC8192..8703;
nenhuma VM de bytecode foi colocada no Arduino ou PC.

`run NOME`, `run all`, `progs` e `send PID VALOR` foram implementados em
`preempt/shell.cm`. `run all` prepara os dez PCBs antes de libera-los juntos.
O carregador usa PID11 como endpoint reservado, sem trata-lo como processo;
seu buffer de recepcao e separado da shell. A conclusao da carga preserva a
vez do PID escolhido para evitar recarga repetida sem progresso.

## 18. Interromper tarefas e preservar contexto sem substituir a CPU

**Antes:** uma tarefa devolvia o processador por yield/bloqueio/termino.
**Agora:** o perfil PREEMPT_OS acrescenta ao datapath original mecanismos de
timer, syscall, falha e salvamento/restauracao; **a escolha do PID continua
em C-minus**, no loop de `preempt/process.cm`. O quantum e1000 fronteiras
seguras de instrucoes de usuario, sem exigir yield nas dez fontes. DIV termina
antes da interrupcao, e o kernel privilegiado nao e preemptado.

`processor/Processor_home_testing/modules/software_os_extensions.v` e
`integrated.v` conectam esses mecanismos. O contexto tem35 palavras:
r0..31,PC,link,flags. Timer/falha preservam o PC ainda nao executado; syscall
retoma na instrucao seguinte. `preempt/kernel.cm` fornece transporte/espera
e filesystem; `process.cm` mantem estados, imagem, PPID e contextos, atende
syscalls e seleciona o proximo processo. O antigo bloqueio global de IN nao
e usado: input() gera syscall que bloqueia somente o PID solicitante.

`fork()` e uma funcao C-minus sobre syscall4, nao uma instrucao obrigatoria
para concorrencia. Copia96 palavras privadas e35 de contexto; retorna PID
filho ao pai e0 ao filho. No teste especifico, paiPID1 recebe2, filhoPID2
registra pai1, e ambos modificam globais e arrays locais independentemente.
O lote dos dez programas nao depende de fork e nao o chama automaticamente.

## 19. Adequar memoria, compilador e temporizacao ao dispositivo real

**Antes:** o perfil cooperativo tinha ROM8192/RAM2048 e tarefas de uma mesma
imagem. **Agora:** `PreemptOS.v` e `PreemptOS_EP4CE10.qpf/qsf` selecionam
explicitamente EP4CE10,ROM8192/RAM3072/cache512, mesmo P1 e SDC. Os46M9K
ficaram todos ocupados; RAM4096 nao cabia. Dez slots96 palavras usam
enderecos virtuais64..159, mapeados para1536..2495; shell2496..2783 e
kernel2784..3071. Cada usuario dispoe de64 palavras estaticas e32 de pilha.

`compiler/src/symbol_table.c`, `codegen/constants.py`, `codegen/codegen.py`
e `codegen/assembler.py` acrescentam os intrinsecos hw_arm/map/install/trap/
cause/read/write, origem de texto configuravel e limites de dados. read/write
usam LD/ST ordinarios. O assembler oferece LIT compacto **opt-in**, somente
no kernel; gera uma carga de literal em vez de quatro instrucoes para uma
constante grande. A emissao anterior continua default. `preempt/build.py`
compoe as fontes e inicializa `messages.json` como dados ASCII compactados.
O kernel ficou8186/8192 e seus estaticos1486/1536: a folga e muito pequena.

`InstructionMemory.v` separa ROM e cache sincronos e registra a instrucao
selecionada em CLOCK_50. `PC_main.v` confirma a borda CPU no mesmo dominio
rapido do contexto restaurado. Resolveram setup/hold negativos sem relaxar
SDC. `DataMemory.v` aceita RAM_WORDS3072 explicitamente. Todos sao opt-in;
a regressao cooperativa no RTL compartilhado passou. O projeto DE2-115 nao
foi alterado por esta etapa.

O hardware restringe PC/operacoes privilegiadas e acessos ao slot do usuario,
mas nao separa pilha de globais dentro dele; nao foi prometida seguranca de
programas arbitrarios. O cache limita512 enderecos, nao garante validade
semantica de todos eles. O compilador nao prova limite dinamico da pilha.

## 20. Identificar processo, comando e arquivo na interface

**Antes:** ps imprimia pares numericos e o sucesso aparecia apenas como ok;
nao havia eco claro do comando nem nome constante do arquivo em edicao.
**Agora:** `preempt/shell.cm` interpreta e apresenta estados por extenso,
com PID e pai. Exemplos em ps: `$> PID 3, pai 2: encerrado com sucesso`;
para operacao da shell: `$> PID 0: comando 7 concluido com sucesso`.
Esse sucesso e da operacao, nao o encerramento do PID0 nem de todos os
programas iniciados por run. ps consulta o termino; nao ha notificacao
assincrona automatica de termino nesta revisao.

`nano` continua editor de linhas em C-minus, agora mostra `Editando: nome`,
conteudo e prompt `nome> `. `.w` grava, `.q` cancela, `.c` limpa. O Arduino
novo apenas ecoa caracteres/linha e envia CRLF antes da resposta; captura
com prompt continua atomica. No Monitor Serial o eco ocorre ao enviar a
linha, pois ele nao transmite tecla por tecla. Sem STATUS periodico;
avisos SPI seguem por mudanca de estado. Saidas de programas usam PID;
token e numero de transporte, nao identificador de comando ou processo.

`send PID VALOR` resolve o compartilhamento do terminal: o SO decide qual
input pendente recebera o inteiro. Arduino nao interpreta send nem escolhe
o processo. Nao ha um interpretador de comandos Linux no UNO.

## 21. Validar o conjunto e organizar a proxima prova fisica

`preempt/model.py` e um modelo de instrucoes e dispositivos brutos para
teste, nao o SO executado na bancada. `test_kernel.py` executa C-minus
compilado com10processos, entradas, fork, arquivos/reboot, carga corrompida,
header invalido, acesso proibido e particoes de pilha observadas.
`test_programs.py` mede resultados/pilhas do catalogo; `test_io_catalog.py`
compila o sketch real para testes host. `tools/run_preempt_kernel.py` e
`tests/preempt_kernel_tb.v` comparam as mesmas imagens no modelo e no RTL.
`tools/run_preempt_os_rtl.py` e os tres benches preempt_os_* cobrem
timer/contexto/limites/PHY e permitem congelar fontes/MIF para fit.

Resultado final:52 testes preemptivos e71 cooperativos PASS; assembler e
analise do compilador PASS;45 cenarios CPU,55 verificacoes de controle e
wrapper PASS;884 bytes textuais e resultados dos10PIDs iguais modelo/RTL.
Regressao RTL cooperativa com2boots PASS. Firmware UNO:20820bytesflash,
1351SRAM,697livres. Quartus:0erros/12avisos,3765LEs,46/46M9K,setupCLOCK50
2.292ns/CPU4.082ns,holdmin0.165ns,30resumos de timing nao negativos e
auditoria de clocks PASS. Caminhos externos SPI seguem dependendo da bancada.

`operating_system/preempt/README.md` fornece os nomes exatos do sketch/SOF,
roteiro WSL, comandos porPID, resultados, retorno e limites. `VALIDATION.md`
registra hashes/medidas e o alcance de cada teste. Guias de entrada do SO,
Arduino e hardware e referencias das skills encaminham o novo perfil sem
apagar o cooperativo. A memoria da tarefa esta em `.agents/tasks/03-microos-preemptivo.md`.
Dois agentes entregaram componentes; a revisao final foi do integrador, sem
parecer independente concluido. Falta testar este par nas placas e registrar
persistencia apos desligamento completo. Nenhum upload fisico foi alegado.

## 22. Conferir o primeiro lote na placa e oferecer execucao sem perguntas

**Antes desta atualizacao:** catalogo10,run all interativo,kernel8186/8192.
O usuario forneceu a transcricao fisica: chegaram as16 saidas previstas dos
dez programas, incluindo bubble1,2,3,7,8,9,matriz100/30 e carga4992. ls/cat
funcionaram durante o lote. O ps veio antes das ultimas saidas, portanto a
confirmacao final de todos encerrados ainda depende de nova consulta. A
transcricao e seus limites estao em
`evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md`.

SPI_BAD113 foi seguido por SPI_RECOVERED; nao se atribuiu causa precisa sem
medicao. OUTPUT apareceu dentro de palavras da shell porque texto e saidas
numericas compartilham Serial e chegam em chunks distintos. E defeito de
apresentacao observado, ainda nao corrigido; nenhum resultado numerico do
log divergiu do esperado. O log nao expoe interrupcoes de timer e sozinho
nao prova todos os mecanismos da preempcao.

**Agora:** `preempt/programs_auto/*.cm` contem dez fontes extras editaveis
que atribuem os valores de teste na propria FPGA. Nao exigem input()/send.
Os originais nao foram editados. `programs.py` compila20 imagens; nomes
automaticos com prefixo a, de asoma a acarga. `shell.cm` aceita `run auto`
para indices10..19 e preserva `run all` para0..9; `run asoma` e `run soma`
podem ser escolhidos individualmente. Nao e um modo global e nao altera
processos em andamento. Continuam dez slots simultaneos; lotes exigem todos
livres. Os headers guardam indices separados, inclusive para algoritmos
que ja nao pediam entrada no original.

`kernel.cm` simplificou suspend() para ctx0, pois somente a shell privilegiada
o chama; os usuarios usam TRAP/contextoctx1 no hardware. Isso abriu espaco
para all/auto sem ampliar memoria:kernel8190/8192,estaticos1490/1536.
`messages.json` atualiza ajuda sem deslocar indices das mensagens.
Nenhuma alteracao de ISA,pinagem ou RTL sintetizavel foi necessaria.

O sketch inicialmente nao cabia:33160/32256bytes. O gerador agora compartilha
arrays PROGMEM identicos de codigo/dados, economizando5436bytes sem reduzir
imagens logicas nem compartilhar dados mutaveis dos PIDs. `catalog.h` e
manifesto foram regenerados:20imagens,flash27724/32256,SRAM1351/2048.
Arduino segue somente como E/S/catalogo: nenhum comando ou input artificial
foi delegado a ele. Uma recompilacao pode reordenar spills no backend;
preservacao das fontes/ABI nao equivale a reproducibilidade binaria absoluta.

`test_programs.py` cobre20fontes,ausencia de input nas automaticas e
compartilhamento do catalogo. `test_kernel.py` cobre loteautomatico completo,
retorno a versao interativa na mesma sessao,mistura individual,limite de
slots e nomes invalidos. `test_io_catalog.py` verifica as20imagens no sketch
real e recusa indice20. `run_preempt_kernel.py --auto` e o bench adaptado
dimensionam catalogo20 e comparam o lote automatico sem fornecer send.

Validacao final desta atualizacao:60testesPASS;modelo/RTL interativo884bytes
e automatico569bytes iguais;16resultados por lote corretos;ArduinoCLI e
Quartus0erros/12avisos PASS;46/46M9K,setup2.292ns/CPU4.082ns,holdmin0.165ns
e auditoria de clocks PASS. As imagens e catalogo finais foram comparados
byte a byte com os usados nas duas simulacoes RTL. Guia e contrato explicam
como escolher versoes e atualizar ambas as placas. A versao automatica
ainda aguarda ensaio fisico; nenhum upload foi realizado pelo agente.

Uma revisao isolada dos arquivos do integrador encontrou duas lacunas nos
testes: concordancia modelo/RTL precisava exigir tambem valores canonicos
e exitcode0, e rollback precisava exigir slots realmente FREE e tarefa
anterior funcionando. Ambas foram corrigidas e ganharam casos de regressao.
Os dois cenarios RTL foram repetidos com os checks adicionais e passaram.
O agente do catalogo revisou somente arquivos do integrador, sem declarar
a propria implementacao como revisao independente; depois foi encerrado.

Antes de editar foi preservado checkpoint **parcial** das fontes/catalogo/
MIF/SOF do primeiro lote, em
`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_preemptivo-primeiro-lote-fontes-imagem/`.
Seus40hashes originais foram conferidos. O backup completo cooperativo
continua separado; nenhum deles captura o conteudo fisico da EEPROM.

## 23. Colocar carga primeiro e iniciar o debriefing conceitual

**Antes:** os lotes seguiam0..9/10..19,com carga no ultimo slot.
**Agora:** sh_run em preempt/shell.cm cria primeiro9/19,depois0..8/10..18.
Em boot limpo carga/acarga recebe PID1 e a primeira vez do escalonador.
Nao e prioridade permanente nem mudanca de quantum. Catalogo,firmware e
programas nao foram reordenados; progs continua mostrando o catalogo antigo.

O objetivo e demonstrar que primeiro inicio nao determina primeiro termino,
usando run auto para retirar a espera de teclado da explicacao. Testes em
preempt/test_kernel.py observam primeiro contexto e exit,nao so OUTPUT.
O runner run_preempt_kernel.py ajusta os inputs e o oracle canonico a nova
associacao de PIDs. Replay do modelo confirmou inicioPID1,14quantums de carga
e exits2,3,4,5,6,7,9,10,8,1. O ultimo nao e inferido da ordem de printf.

O acrescimo ultrapassava a ROM. process.cm manteve task1/task2,rotulos
exigidos pelo hw_entry compartilhado,como stubs return nao usados; so task0
e realmente iniciado pelo kernel,usuarios continuam com imagens/TRAPproprios.
Resultado8192/8192instrucoes,1489/1536estaticos. Nao ha instrucao livre.
Nenhum arquivo de perfil cooperativo ou RTL sintetizavel mudou.

Os60 testes WSL passaram; Quartus e clocks/timing atuais passaram. Firmware
nao mudou e nao precisou de nova compilacao. O novoSOF e os hashes estao em
preempt/VALIDATION.md. A nova ordem ainda requer ensaio na placa.

O debriefing foi iniciado em `debriefing/01-visao-geral.md`: objetivo central,
responsabilidades PC/UNO/FPGA,correcao do prototipo inicial,preparacao versus
execucao,e fronteira entre checkpoint cooperativo e evolucao preemptiva.
Inclui diagramas Mermaid de blocos e dos dois tipos de escalonamento.
A proxima parte,com codigo/diffs,fica aguardando o pedido explicito do usuario.
Nenhum commit ou push foi realizado.
