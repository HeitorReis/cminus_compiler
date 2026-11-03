# Comandos do microOS: sintaxe, variações e comportamento

Verificado contra o código em 2026-11-03. Este guia descreve a shell do
**perfil preemptivo atual**, em C-minus na FPGA, com catálogo de vinte imagens
e carga primeiro nos lotes. O PC é terminal; o Arduino transporta E/S.

## 1. Como enviar uma linha

- Monitor Serial:115200 baud e terminação Nova linha. O firmware também aceita
  CR e CRLF. Enviar uma linha e esperar o próximo prompt antes da seguinte.
- `/$` é o prompt: não digitar esses caracteres como parte do comando.
- Comandos usam letras minúsculas. Espaços e tabulações separam argumentos;
  espaços antes/depois e separadores repetidos são aceitos.
- A linha tem até 63 caracteres ASCII, sem contar sua terminação. O nome do
  comando tem até 6 letras `a` a `z`; cada argumento tem até 11 caracteres,
  mas regras específicas podem impor um limite menor.
- Não há aspas para agrupar argumentos, escapes, expansão de variáveis,
  encadeamento por `;`, pipes ou redirecionamento. Aspas/asteriscos podem ser
  caracteres literais em um nome; não ganham semântica de shell Linux.
- Uma linha vazia ou só com separadores volta ao prompt sem executar comando.
- A edição antes de clicar Enviar no Monitor Serial pertence ao PC. O firmware
  não implementa edição de linha por teclas Backspace/Delete nem atalhos ANSI.

Exemplos equivalentes: `help` e `  help  `; `send 2 10` e `send   2   +10`.
`RUN soma` é inválido. Nomes de arquivo/programa são comparados exatamente:
`run SOMA` não encontra o programa `soma`.

## 2. Lista completa dos 18 comandos

`NOME`, `ORIGEM`, `DESTINO`, `PID`, `VALOR`, `INICIO` e `QUANTIDADE` abaixo são
marcadores explicativos: substituí-los, sem digitar os nomes dos marcadores.

| Comando e sintaxe | Argumentos | O que faz | Exemplo |
|---|---:|---|---|
| `help` |0|Lista os comandos e formas de iniciar programas|`help`|
| `pwd` |0|Mostra o único diretório, `/`|`pwd`|
| `cd /`, `cd .`, `cd ..` |1|Aceita permanecer na raiz; não há subdiretórios|`cd /`|
| `ls` |0|Lista arquivos do volume: nome e tamanho em bytes|`ls`|
| `cat NOME` |1|Lê e mostra o conteúdo do arquivo|`cat demo`|
| `nano NOME` |1|Abre o editor de linhas do arquivo ou prepara arquivo novo|`nano nota`|
| `cp ORIGEM DESTINO` |2|Copia conteúdo; pede confirmação se o destino existir|`cp nota copia`|
| `mv ORIGEM DESTINO` |2|Renomeia; recusa destino existente|`mv copia outra`|
| `rm NOME` |1|Remove arquivo, sem confirmação adicional|`rm outra`|
| `mount` |0|Lê e valida os metadados do volume|`mount`|
| `format` |0|Solicita confirmação e formata o volume de arquivos|`format`|
| `progs` |0|Lista nomes e tamanhos das 20 imagens do catálogo|`progs`|
| `run NOME`, `run all`, `run auto` |1|Inicia uma imagem ou um dos lotes de dez|`run auto`|
| `send PID VALOR` |2|Entrega inteiro a um processo bloqueado em input|`send 2 10`|
| `ps` |0|Mostra PID, pai e estado dos processos existentes|`ps`|
| `regs` |0|Mostra35 campos do contexto salvo da shell|`regs`|
| `mem INICIO QUANTIDADE` |2|Lê uma faixa do buffer de metadados|`mem 0 10`|
| `exit` |0|Encerra a shell, deixando de oferecer o prompt|`exit`|

Não há opções opcionais escondidas: os números de argumentos da tabela são
exatos. `help run`, `ls -l`, `ps 1` e `regs 1` são recusados.

## 3. Navegação e arquivos

### `help`

Mostra ajuda estática. Não recebe o nome de outro comando como argumento.
A forma resumida `run nome/all/auto` na ajuda significa as três alternativas
`run NOME`, `run all` e `run auto`; não se digita a barra entre alternativas.

### `pwd`

Imprime `/`. O projeto não mantém uma árvore de diretórios.

### `cd`

As formas aceitas são exatamente `cd /`, `cd .` e `cd ..`. Todas permanecem
na raiz. `cd pasta`, `cd /pasta` e `cd ../` retornam operação não suportada.
`cd` sem argumento é inválido. Esse comando não cria diretórios.

### `ls`

Lista os slots de arquivo ocupados, na ordem interna dos slots. Por exemplo,
`teste 4` significa arquivo teste com 4 bytes; não é PID nem estado.
Não ordena por nome, não recebe caminho e não possui `-l`, `-a` ou filtros.

### `cat`

`cat NOME` lê o arquivo existente e acrescenta uma quebra de linha à
apresentação. Se o conteúdo já termina em LF, uma linha em branco extra
pode aparecer. Não concatena múltiplos arquivos em um único comando.

### `nano`

`nano NOME` abre um editor de **linhas**, não o nano completo do Linux.
Mostra o nome e o conteúdo atual. Cada linha normal digitada é acrescentada
ao buffer com um byte LF ao final. Não há movimentação de cursor ou edição
de uma posição arbitrária do conteúdo. Para reescrever, limpar o buffer.

| Entrada no editor | Efeito |
|---|---|
| Texto normal |Acrescenta a linha e LF ao buffer|
| Linha vazia |Acrescenta apenas LF|
| `.c` |Limpa apenas o buffer em edição; continua no editor|
| `.w` |Tenta salvar e, se conseguir, sai para a shell|
| `.q` |Sai descartando alterações; não salva nem cria o arquivo novo|

As três entradas especiais devem ser exatas, sem espaços. `.w texto` ou
`.q ` são texto comum. Não há escape para gravar uma linha exatamente `.w`,
`.q` ou `.c` por esse editor. Se uma gravação falhar, o erro é mostrado e
o editor pode continuar aberto. Não existe autosave.

Exemplo de substituição do conteúdo, enviando cada linha no contexto certo:

```text
nano nota
.c
ola
.w
```

Ao voltar ao prompt, `cat nota` deve mostrar ola. O arquivo contém4 bytes:
três letras e LF. Para salvar vazio: `nano nota`, depois `.c` e `.w`.
Um resultado de comando bem-sucedido após `.q` significa que o editor saiu
normalmente; não significa que gravou.

### `cp`

`cp ORIGEM DESTINO` lê a origem inteira e substitui o conteúdo do destino.
Se o destino não existe, tenta criá-lo. Se existe, apresenta `confirm 12345`.
Enviar exatamente `12345` na próxima linha autoriza a cópia; qualquer outra
resposta cancela com erro -22. A confirmação não leva nome de comando.
Não há `-r`, `-f` ou cópia entre diretórios. Copiar um arquivo sobre ele mesmo
é recusado com -22. O volume precisa ter slot livre se o destino for novo.

### `mv`

`mv ORIGEM DESTINO` altera o nome nos metadados, sem copiar dados para outro
dispositivo. O destino deve estar livre: não há confirmação de sobrescrita,
e `mv nota nota` também é recusado como destino existente (-17).

### `rm`

`rm NOME` remove a entrada do arquivo. Não pede confirmação e não possui
lixeira, opção recursiva ou remoção por padrões. `rm *` procura um arquivo
com nome literal `*`; não significa remover todos.

### `mount`

Lê o bloco de metadados, valida entradas, nomes e tamanhos e disponibiliza o
volume quando consistente. A shell já tenta montar no boot. `mount` não
formata nem cria arquivos, e não recebe `/dev/...` ou ponto de montagem.

### `format`

`format` pede `confirm 12345`; só a resposta exata `12345` permite continuar.
Apaga os arquivos do volume e reinicializa seus metadados. Não apaga o catálogo
de programas na flash, não muda o firmware e não reinicia os processos.
Não há `format 12345`: confirmação é uma segunda linha, após o pedido.
Não é necessário formatar ao atualizar o firmware ou o SOF.

### Limites comuns dos arquivos

- Até4 arquivos, até 64 bytes por arquivo, nomes de 1 a 7 caracteres.
- Nomes aceitam ASCII imprimível sem espaço, `/` ou `\`. São sensíveis a
  maiúsculas/minúsculas. A shell não interpreta caminhos, extensões ou aspas.
- O editor aceita texto ASCII e tabulações, e acrescenta LF por linha.
  Seu limite de 64 bytes inclui todos esses LFs; excesso retorna -28.
- Arquivo ausente retorna -2. Volume não montado/falha de dispositivo pode
  retornar -5. Arquivo aberto ou recurso ocupado pode retornar -16.
- Criar texto com nano não cria um executável: arquivos e catálogo de código
  são recursos separados. Não há compilador funcionando dentro da shell.

## 4. Programas e processos

### `progs`

Lista vinte nomes com seu tamanho em palavras de instrução de 32 bits.
`soma 182` significa182 instruções na imagem, não182 processos ou bytes.
A listagem é o catálogo e não a ordem da fila. A consulta de headers não
significa que todos os programas já foram carregados ou executados.

### `run`

| Forma | Funcionamento |
|---|---|
| `run NOME` |Cria um processo para a imagem com aquele nome; informa seu PID/estado|
| `run all` |Prepara e libera o lote das dez imagens originais/interativas|
| `run auto` |Prepara e libera as dez versões com valores fixados em C-minus|

A escolha é por início, não um modo global. Não altera programas que já
estão em execução. É possível misturar versões individuais até dez usuários
ativos; cada lote exige dez slots livres. Processo encerrado pode ter seu
PID reutilizado. Se um lote falhar antes da liberação, os novos slots
reservados são devolvidos; falhas posteriores da carga são reportadas pelo
estado/resultado do processo.

O sucesso de `run` confirma a operação de início; não espera os programas
terminarem nem garante que não haverá falha posterior. `run all auto`,
`run auto soma` e `run soma 10` são inválidos: run recebe um argumento.
Não há execução pelo nome direto, `./programa`, extensão ou caminho no disco.

| Original | Automático | Entrada de teste da versão original | Saída esperada |
|---|---|---|---|
|`soma`|`asoma`|10|55|
|`fat`|`afat`|5|120|
|`fib`|`afib`|10|55|
|`primo`|`aprimo`|29|1|
|`maior`|`amaior`|Nenhuma|25|
|`busca`|`abusca`|15|4|
|`bubble`|`abubble`|Nenhuma|1,2,3,7,8,9|
|`mdc`|`amdc`|48 e depois 18|6|
|`matriz`|`amatriz`|Nenhuma|100 e30|
|`carga`|`acarga`|Nenhuma|4992|

Exemplos válidos: `run soma`, `run asoma`, `run mdc`, `run amdc`, `run carga`,
`run acarga`. Todos os vinte nomes da tabela podem ser usados com run.
As versões maior/bubble/matriz/carga originais já não pediam entrada.
Os valores das versões automáticas são atribuídos dentro dos programas
C-minus na FPGA; o Arduino não fornece respostas artificiais.

Os dois lotes começam por carga/acarga. Em boot limpo, a associação atual é:

| PID | Original / automático | Entrada original pela shell |
|---|---|---|
|1|carga / acarga|Nenhuma|
|2|soma / asoma|`send 2 10`|
|3|fat / afat|`send 3 5`|
|4|fib / afib|`send 4 10`|
|5|primo / aprimo|`send 5 29`|
|6|maior / amaior|Nenhuma|
|7|busca / abusca|`send 7 15`|
|8|bubble / abubble|Nenhuma|
|9|mdc / amdc|`send 9 48`, esperar novo input, `send 9 18`|
|10|matriz / amatriz|Nenhuma|

Para demonstração sem teclado: `run auto`, aguardar as16 saídas e consultar
`ps`. A primeira vez de carga não lhe dá prioridade permanente. Logs da
imagem antiga têm soma no PID 1 e carga no PID 10; não misturar essas tabelas.

### `send`

`send PID VALOR` entrega um inteiro a um processo que esteja bloqueado
especificamente em `input()`. PID deve ser de 1 a 10; PID 0 é a shell e PID 11
é endpoint interno do carregador, não destino de send.

VALOR é decimal com sinal opcional `+` ou `-`, no intervalo
**-2147483648 a 2147483647**. Exemplos: `send 2 10`, `send 2 +10`,
`send 2 -5`, `send 2 0`. A aceitação do inteiro pelo SO não prova que ele
seja uma entrada adequada ao algoritmo daquele programa.

O comando não envia texto, não aceita hexadecimal, não cria processo e não
preenche uma fila de inputs futuros. Se o PID estiver pronto, encerrado ou
bloqueado por saída, retorna -22. Nesse caso aguardar a espera de entrada
e repetir a linha completa. Para MDC, enviar o segundo número só após a
segunda espera. `send 9 48 18` tem argumentos demais e é inválido.

O PID é decimal sem sinal; zeros iniciais são aceitos dentro dos limites
do analisador. Os inteiros auxiliares PID/INICIO/QUANTIDADE passam por um
parser limitado a 7 dígitos e valor máximo2048 antes da validação específica.
Isso não amplia seus intervalos efetivos: PID continua1..10.

### `ps`

Lista processos cujo slot não está livre. Mostra PID, pai quando PID>0 e
estado por extenso. Não aceita PID ou opções. O pai0 significa que a shell
criou o processo; um filho de fork pode ter outro pai.

| Estado | Significado |
|---|---|
|pronto|Pode executar, aguardando sua vez; pode ainda precisar concluir o epílogo após OUTPUT|
|executando|Está usando a CPU; PID 0 normalmente aparece assim enquanto executa ps|
|aguardando E/S|Bloqueado em uma operação; não distingue no texto input e output|
|encerrado com sucesso|Terminou com código zero|
|encerrado com erro N|Terminou com código diferente de zero|
|carregando|Estado interno de preparação do lote; não significa necessariamente transferência de código naquele instante|

As linhas são produzidas sequencialmente e não formam snapshot global atômico.
O término não é anunciado automaticamente como linha de ps: consultar o comando.
Ver um último OUTPUT não prova que o processo já executou exit.

## 5. Inspeção e encerramento

### `regs`

Imprime35 pares `indice valor` do **contexto salvo da shell, ctx0**. Índices0..31
são r0..r31;32 é PC,33 é link e34 são flags empacotadas. Não é uma leitura
instantânea dos registradores atuais da CPU ou uma consulta a outro PID.
Não existem `regs 1`, escrita de registrador ou opção de seleção de processo.

### `mem`

`mem INICIO QUANTIDADE` imprime pares `indice valor` do buffer metadata[64].
INICIO e QUANTIDADE são decimais sem sinal: início0..63, quantidade1..16,
e a soma deve ser no máximo64. Exemplos válidos: `mem 0 10`, `mem 48 16`,
`mem 63 1`. `mem 63 2`, `mem 0 17` e `mem -1 1` são inválidos.

Esses números são índices de palavras de metadados, não endereços físicos
globais de RAM nem bytes. Os primeiros40 índices são os quatro registros
de 10 palavras: oito posições de nome, tamanho e indicador de uso. O restante
é reservado pelo formato atual. Não há escrita por mem ou dump arbitrário
da memória de um usuário.

### `exit`

Encerra a shell PID 0, imprime bye e deixa de oferecer prompt. Não é shutdown
da placa, não apaga arquivos e não encerra automaticamente os demais usuários.
Eles podem continuar produzindo OUTPUT. Para recuperar a shell no fluxo atual,
reiniciar a FPGA; isso também reinicia o estado volátil dos processos.

## 6. Mensagens, identificadores e erros

| Elemento | Significado |
|---|---|
|`/$`|Prompt da raiz; entrada de comandos|
|`$>`|Prefixo visual de resposta do SO|
|`PID`|Identifica processo/slot; não é número de comando|
|`pai`|PID que criou o processo|
|`comando N`|Identifica tentativa de comando da shell; não é PID nem token|
|`token=N`|Identifica pedido de E/S daquele PID; não conta quantums|
|`value=N`|Dado numérico produzido pelo programa|
|`concluido com sucesso`|A operação da shell retornou sem erro; não equivale ao término de todos os processos|

O comando0 do boot corresponde à montagem inicial, antes das entradas humanas.
Comandos não vazios analisados pela shell incrementam command_id, incluindo
tentativas como p1 que são inválidas. Respostas a confirmações e linhas do
editor não são novos comandos do laço principal. Erros ao receber uma linha
podem ser mostrados com o identificador corrente, sem um novo incremento.

Tokens são contadores de 8 bits porPID, com volta após 255; não são únicos
globalmente e não devem ser interpretados como progresso do escalonador.
Uma operação pode avançar o token sem produzir OUTPUT. O token não é o bit
de sequência do frame SPI; são camadas diferentes do protocolo.

| Código | Significado neste projeto | Situação típica |
|---:|---|---|
|-2|Não encontrado|Arquivo ou nome de programa ausente|
|-5|Falha de E/S/volume indisponível|Falha de transporte, bloco ou montagem|
|-8|Imagem inválida|Header ou checksum recusado pelo carregador|
|-9|Handle inválido|Erro de operação de arquivo no kernel|
|-11|Sem slot de processo|run individual/lote sem recursos suficientes|
|-14|Falha de usuário/contexto|Processo viola limites ou mecanismo protegido; pode aparecer como término com erro|
|-16|Recurso ocupado|Handle/operação/dispositivo ocupado|
|-17|Destino existente|mv tenta usar nome já ocupado|
|-22|Entrada/argumento inválido|p1, argumento extra, send fora de hora, confirmação incorreta|
|-28|Sem espaço|Sem slot de arquivo ou buffer do editor excedido|
|-38|Comando/serviço não implementado|Nome sintaticamente válido, mas desconhecido|
|-95|Operação não suportada|cd para diretório inexistente no modelo ou versão de console incompatível|

Números negativos produzidos por OUTPUT também podem ser dados do programa;
interpretar a operação antes de considerá-los erro. WARN SPI_BAD e
WARN SPI_NO_VALID são diagnósticos do enlace do Arduino, não comandos nem
códigos de término da CPU. INFO SPI_RECOVERED indica recuperação da janela
de monitoramento. OUTPUT pode entrar entre chunks do texto da shell,
quebrando uma palavra; esse problema de apresentação ainda está documentado.

## 7. Formas que não existem

Não há `mkdir`, `touch`, `echo`, `kill`, `wait`, `reboot`, `shutdown`, `exec`,
`fork` ou `yield` como comandos de shell. Também não há `ls -l`, `rm -r`,
`cat a b`, `run soma 10`, `ps PID`, `regs PID`, pipes ou `>` para arquivos.
Esses exemplos não são aliases das operações existentes.

`fork()`, `yield()`, `input()` e `output()` são funções disponíveis na
compilação de programas C-minus desse perfil, não linhas de comando.
Os códigos numéricos0..4 da demo antiga não pertencem à shell atual.

## 8. Versões anteriores e comandos do computador

O baseline em target/shell.cm oferece help,ls,cat,rm,cp,mv,nano,ps,pwd,cd,
mount,format,exit,mem,regs, mas não progs/run/send. Tem três tarefas fixas,
ps numérico e outro firmware/projeto. A demo numérica target/demo.cm também
é outro perfil: após a primeira entrada do byte de demo, o menu 700 aceita
0 (sair),1 (novo byte),2 (formatar com confirmação 12345),3 (estados),4 (contexto).
Não enviar esses números à shell textual esperando o mesmo menu.

Os exemplos abaixo são do **WSL/PC**, nunca para o prompt `/$`:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler
python3 -B -m operating_system.preempt.programs
python3 -B -m operating_system.preempt.build
python3 -B -m unittest discover -s operating_system/preempt -q
python.exe -B tools/run_preempt_kernel.py --auto
```

São preparação/verificação offline, não novos comandos implementados pelo SO.
Para programação, ligação e seleção de SOF/sketch, seguir [README.md](README.md).

## 9. Fontes conferidas

- [shell.cm](shell.cm): sh_parse/sh_arg, linhas 154 e174; editor264;
  confirmação 231; catálogo341; run370; send409; dispatcher448; task0 em 550.
- [kernel.cm](kernel.cm): nomes218; montagem284; formatação335;
  abertura363; E/S412; alteração470.
- [process.cm](process.cm): syscalls e término em user_return, linha 154.
- [firmware](../io_module/preempt_os_io/preempt_os_io.ino): captura e limites
  em terminal, linha 416; eco configurado na linha 14.
- [messages.json](messages.json): textos de ajuda, editor e confirmação.
- [shell cooperativa](../target/shell.cm) e [demo numérica](../target/demo.cm):
  usados apenas para distinguir o histórico dos comandos atuais.

Esta entrega documenta e confere a interface; não acrescenta comandos nem
altera a execução do SO. O inventário CSV anterior é uma captura do momento
em que foi gerado; novos documentos não alteram retroativamente aquela captura.
