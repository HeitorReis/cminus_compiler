# Shell C-minus / E/S textual (v2)

O processador FPGA interpreta comandos e decide processos, memoria e arquivos.
O UNO nao reconhece comandos: captura linhas, transmite bytes e atende blocos.
O PC e apenas terminal. Nenhuma excecao temporaria a essa divisao nesta entrega.

Ops1..5 e quadros SPI A5/5A/CRC/ACK/SEQ permanecem compativeis com o menu
numerico. Novos opcodes requerem carregar firmware e imagem FPGA correspondentes.

| Op | Request apos header | Resposta apos header |
|---|---|---|
|6 READLINE|nada|status; se0,64 palavras-byte, terminador NUL e padding zero|
|7 WRITETEXT|comprimento0..32 e exatamente32 palavras-byte|status|
|8 CONSOLE_INFO|nada|status; se0,versao2|
|9 READLINE_PROMPT|comprimento0..32 e exatamente32 palavras-byte|status; se0,64 palavras-byte como READLINE|

A shell consulta CONSOLE_INFO antes de enviar texto. Firmware antigo responde
erro: a tarefa emite OUTPUT numerico-95 e termina, sem enviar payload textual.
READLINE_PROMPT arma a captura antes de exibir o prompt, na mesma aceitacao.
A shell usa esse opcode para nao perder entrada digitada logo apos o prompt.
WRITETEXT sozinho nao arma entrada. Prompts sao limitados a32bytes e nao se
misturam com uma saida anterior no buffer da shell. Nao enviar linhas em rajada.
Se outra entrada possuir o terminal, op9 respondeEBUSY sem mostrar prompt;
nao retem a palavra SPI esperando uma pessoa. A shell cede CPU e repete o
pedido apos essa resposta explicita, conservando o texto do prompt.

Payloads RX ficam em rxdata[192],64palavras porPID. TX usa blockdata separado.
A shell reaproveita somente RXdoPID2 para a linha. Respostas de outrosPIDs
nao alteram o buffer antes de o solicitante retomar.

READLINE aceita ate63 caracteres ASCII32..126 ou TAB; CR/LF termina e CRLF
conta uma vez. Vazio e valido; overflow, NUL ou outro controle retorna-22 sem
payload depois de consumir ate fim da linha. INPUT numerico e READLINE usam
a mesma fila FIFO limitada, um pedido porPID. A FPGA emite os prompts de
READLINE_PROMPT, com texto decidido pela FPGA. O Arduino nao acrescenta prefixos nem novas linhas a
WRITETEXT; deve consumir32 palavras mesmo para argumentos invalidos e nao
bloquear SPI quando UART esta cheio. Apenas comprimento bytes sao exibidos,
mas todas32 palavras precisam representar bytes. O envio depende de espaco
UART, com limite32. Erros nao tem payload. ACK SPI nao significa comando concluido.

A shell roda como PID2 e aguarda entrada bloqueando apenas essa tarefa.
ROOT unica,4 arquivos, nomes1..7 caracteres sem espaco ou barras,64bytes/arquivo.
Comandos: help,ls,cat,rm,cp,mv,nano,ps,pwd,cd,mount,format,exit,mem,regs.
Sem aspas, pipes, expansao ou execucao de arquivos; cd aceita somente /, . e ..
na raiz. cp pede confirmacao antes de sobrescrever; mv recusa destino existente.
format exige confirmacao12345 e nunca ocorre automaticamente. nano e editor
por linhas: .w salva, .q cancela, .c limpa buffer; nao e GNU nano/ANSI.
mem INDEX COUNT inspeciona somente o buffer de metadados64palavras, COUNT1..16;
nao aceita enderecos arbitrarios. regs mostra o contexto salvo doPID0.

Build numerico e shell explicitos; fontes comuns devem ter dono unico.
Medir ROM, dados, pilhas, SRAM UNO, fit e timing. Nao atribuir simulacao ao
hardware. O teste informado de2026-11-02 recuperou65 apos reinicio e gravou66;
desligamento completo e shell fisica ainda precisam de ensaio.
