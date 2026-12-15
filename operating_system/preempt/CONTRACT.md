# Perfil preemptivo: contrato de integracao

Perfil interativo com primeiro log fisico fornecido pelo usuario; versao
automatica nova ainda sem ensaio fisico. Validacao discriminada em VALIDATION.md.
Roteiro de carga e limites: [README.md](README.md).
SO, shell, loader, PCBs, fork e escolha do proximo PID executam em C-minus
na CPU original. Arduino somente texto, blocos EEPROM e catalogo imutavel
de imagens nativas em PROGMEM. PC compila/programa antes do ensaio e depois
funciona somente como terminal. Nao e um SO Python nem escalonador RTL.

## Checkpoint anterior

`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_205147_shell-cooperativa-validada/`
contem workspace.zip/manifest.json/README.md:9685arquivos,816135401bytes
originais,436858818bytesZIP, SHA256
`d8a23e9bd90af83ac1f96e76d5012bd7197e6ec493271b0521146829cc0c53e5`.
Todos os hashes de entradas foram verificados. Inclui .git/dirty/untracked,
toolchain e imagens. Exclui reference/ sem leitura e locksQuartus.flock.
Restaurar numa pasta vazia, preservando o desenvolvimento atual; nao gitclean.
EEPROM real e estado vivo da FPGA nao sao capturados por backup de arquivos.

## Memorias e contexto

- KernelROM8192palavras, cache512emPC8192..8703. RAM3072x32, nao4096:
 8192+3072+512=11776palavras32bits,46M9K usados no limite fisico.
- Estaticos64..1535; dezslots96palavras em1536..2495; shell2496..2783;
 kernel2784..3071. Cada slot tem64globais/literais e32pilha. Os dez programas
 medidos usam ate20dados e14palavras de pilha; programas maiores sao limitados.
- Usuario usa enderecos virtuais64..159: globais64..127,pilha128..159,
 SP/FPinicial159. O hardware traduz para slotBase+(addr-64); fork copia os96
 words e35decontexto preservando ponteiros virtuais, sem heuristica.
- Contexto:r0..31,PC32,link33,flags34. C-minus guarda banco de dez contextos;
 ctx1 e somente o ativo. PID0shell,1..10usuarios,PID11loader reservado.
- RXbulk tem buffers distintos shell64palavras e loader32. Os programas
 nativos atuais usam syscalls escalares; nao ha RXbulk porusuario neste perfil.

## Mecanismos opt-in PREEMPT_OS

| Funct10 | Primitiva | Contrato |
|---|---|---|
|5|hw_arm(save[],kernel[]) / arm Rh,Ro|Define destino do snapshot e retorno ao kernel; nao escolhe PID|
|6|hw_map(base) / map Rh|Define base de dados do usuario|
|7|hw_install(offset,word) / install Rh,Ro|Escreve cache de instrucoes0..511|
|8|hw_trap(op,arg) / trap Rh,Ro|Syscall usuario->kernel; op/arg nos r1/r2; retorno em r0|
|9|hw_cause() / cause Rd|0quantum,1syscall,2fault|
|10|lit Rd,[RAMaddr15]|Carga de literal compacta somente no kernel; opt-in no assembler|

Default dos perfis antigos permanece desligado. O assembler compact_literals e exclusivo deste kernel e preserva o modo
anterior por padrao. Evita a expansao4instrucoes das constantes grandes.
hw_read/hw_write baixam para
LOAD/STORE ordinarios e nao novas instrucoes. Timer conta instrucoes/bordas
CPU concluídas do usuario, quantumdefault1000; independe de chamadas yield.
Interromper somente em fronteira segura e depois de DIV concluir. Timer/fault
salvam PC da proxima instrucao ainda nao executada; syscall salvaPC+1.
Kernel nao e preemptado; syscall4fork duplica contexto/dados de usuario,
retornaPIDfilho no pai e0no filho. Nao confundir fork com o temporizador.

Somente neste perfil, InstructionMemory tem leitura sincrona de ambos os
bancos e um segundo registro no CLOCK_50 para a instrucao selecionada.
PC_main confirma a borda de descida da CPU na proxima borda CLOCK_50, no mesmo
dominio do contexto restaurado. Isso resolveu setup/hold sem relaxar SDC.
Os defaults antigos continuam desligados e foram regressados no RTL.
Os limites do slot nao separam pilha de globais internamente; o limite32 de
pilha foi verificado nos casos executados, nao provado para qualquer fonte.

## Catalogo no Arduino

Indices0..9: programas01..10canonicos do compilador, nomes soma/fat/fib/primo/
maior/busca/bubble/mdc/matriz/carga. Indices10..19: fontes extras em programs_auto,
mesmos nomes com prefixo a, entradas atribuidas em C-minus na propria FPGA.
Cada imagem tem ate512instrucoes e64palavras iniciais
de dados. Nao armazenar fontes C-minus para interpretar no UNO.

Request header C0/op/PID/token e respostaD0/op/PID/token,status preservados.
Ops1..9 preservados, CONSOLE_INFO novo firmware retorna3. Novas operacoes:

| op | argumento | payload de sucesso |
|---|---|---|
|10CODE|programa*512+offset,offsetmultiplo32|32palavras nativas, paddingzero|
|11HEADER|programa0..19|32palavras nativas|
|12DATA|programa*64+offset,offset0ou32|32palavras nativas|

Header:0magic0x434D5032,1versao1,2codewords,3entryoffset,4datawords,5soma32
das instrucoes,6indiceprograma,8..15nomeASCII/NUL. Erros nao tem payload.
Payloads nativos nao devem ser truncados/validados como bytes. EEPROM continua
o volume de arquivos; catalogoFlash independente e somente leitura.
Arrays identicos do catalogo podem compartilhar armazenamento PROGMEM sem
mudar os20 headers/indices ou os dados privados de processos na FPGA.

## Aceite e apresentacao

Preservar shell/arquivos cooperativos e firmware anteriores separados.
Testar dez contextos, tarefas semyield, E/S bloqueada com pares avancando,
forkcomretornos distintos e globais separados, corrupcao/limites, backend,
modelo, RTL e fitEP4CE10. Nao alegar ensaio fisico sem transcricao/ensaio.
Incluir lista funcional de alteracoes e interface PID/PPID/operacao: exemplos
`$> PID 0: encerrado com sucesso` e `$> PID 3, pai 2: encerrado com sucesso`.
Exito de comando da shell nao significa encerramento do processo; diferenciar
"comando concluido" de "encerrado". Numeros de operacao nao sao tokensSPI.

## Console de processos

run NOME inicia uma imagem; run all prepara dez antes de torna-las READY.
run auto prepara indices10..19 sem inputs de usuario. Ambos exigem dez slots
livres. O limite permanece dez usuarios, nao vinte simultaneos. A versao e
selecionada por inicio; nao e um modo global que altere tarefas em andamento.
Os lotes criam primeiro a imagem9/19 (carga/acarga), depois0..8/10..18.
Em boot limpo isso associa PID1 a carga e a primeira vez do escalonador.
Nao altera o round-robin nem concede prioridade permanente a essa tarefa.
progs lista os nomes. input() do usuario bloqueia o PID no C-minus, e
send PID VALOR o acorda: o SO interpreta a linha e fornece o retorno da syscall.
O Arduino nao escolhe PID nem confunde esse valor com comando de outra tarefa.
ps mostra PID/PPID e estado por extenso. Sucesso do comando run nao e termino
do programa; encerrado com sucesso so aparece para state4/exitcode0.

suspend() e exclusivo da shell privilegiada e salva ctx0; usuarios nunca
chamam essa funcao do kernel, pois seus wrappers usam TRAP e ctx1 e salvo
pelo hardware. A simplificacao retirou um ramo legado para caber run auto
em ROM8192. Para por carga primeiro, os dois rotulos de tarefa legada1/2
exigidos pelo hw_entry generico foram mantidos como stubs return nao usados;
o kernel so entra em task0, e os usuarios entram em suas proprias imagens.
O kernel atual ocupa8192 instrucoes e1489 estaticos.
