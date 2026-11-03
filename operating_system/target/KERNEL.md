# Kernel C-minus para o alvo FPGA

`kernel.cm` contem nucleo/arquivos/tarefas0e1; `scheduler.cm` contem main e
inicializacao. O builder junta `demo.cm` (menu numerico) ou `shell.cm`
(comandos textuais, --console shell). Tudo compila numa unica imagem.
Escalonamento,
PCBs, bloqueio, filesystem e menu executam em C-minus no datapath original.
Somente `hw_switch`, `hw_available`, `hw_poll`, `hw_send` e `hw_entry` sao
intrinsecos de hardware; `yield`, `input`, `output` e todas as chamadas de
arquivo sao funcoes regulares. Nao usa SYS, kernel Python, filesystem no PC
nem `reference/`.
O contrato externo e [CONTRACT.md](CONTRACT.md).
Para operar o menu e carregar firmware, seguir [USAGE.md](USAGE.md); para
cabos, tensoes e conector FPGA ainda pendente, seguir [HARDWARE.md](HARDWARE.md).

## Imagem e memoria

Medicao local da fonte final em 2026-10-14, com o compilador disponivel:
**3996/4096 palavras de ROM**, margem de 100 palavras. Dados/literais ocupam
**548/1024 palavras**, incluindo as 64 palavras reservadas iniciais: uso efetivo
de 484 das 960 palavras permitidas em 64..1023. Os globais declarados somam
378 palavras; o restante inclui literais/enderecos gerados pelo assembler.
Nao aumentar a ROM implicitamente para esconder excesso de codigo.

| Contexto | Array de 35 palavras | SP/FP inicial | Pilha inclusiva |
|---|---|---|---|
| kernel/main | `kernelctx` | 2047 | 1792..2047 |
| PID 0 | `ctx0` | 1279 | 1024..1279 |
| PID 1 | `ctx1` | 1535 | 1280..1535 |
| PID 2 | `ctx2` | 1791 | 1536..1791 |

Todos os contextos sao zerados em C-minus. Cada tarefa recebe `hw_entry(pid)`
no indice 32, apontando ao prologo de `task0/1/2`. A primeira troca salva o
kernel real em `kernelctx`. Indices 0..31 sao registradores, 32 e PC, 33 e link,
34 sao flags. r29 e SP, r31 e FP. Enderecos de contexto e argumentos array
sao absolutos na RAM compartilhada; nao existe aritmetica de ponteiros no C-.
Campos compartilhados escalares usam arrays de uma palavra para explicitar
suas gravacoes. Variaveis locais e chamadas seguem spills/retorno C normais.

`state[3]`: READY=1, RUNNING=2, BLOCKED=3, TERMINATED=4. Somente `main` escolhe
a proxima READY, circularmente depois de `last`. `yield` volta ao kernel;
`request` bloqueia apenas o solicitante ate receber resposta completa.
`task_exit` marca TERMINATED e troca contexto sem retornar; tarefas devem
fechar seus arquivos antes de sair. Nenhuma tarefa troca diretamente para
outra. Sem READY, o kernel continua consultando RX, inclusive apos todas sairem.

## I/O e falhas

Uma requisicao pendente por PID, com token de oito bits. Headers usam
`-1073741824 + op*65536 + pid*256 + token`; respostas usam base `-805306368`.
O parser possui fases header/status/payload, conserva quadros parciais e
consome no maximo 80 palavras por chamada. Respostas antigas validas sao
drenadas sem concluir outro token. INPUT bem-sucedido recebe uma palavra;
READ_BLOCK recebe exatamente 64 bytes em palavras, validados em 0..255.
O buffer de bloco e compartilhado somente sob o lock de filesystem.

`hw_send` confirma enfileiramento, nao conclusao da operacao. Cada palavra tem
ate 512 tentativas de envio, consultando RX entre recusas. Um timeout ou header
malformado marca transporte quebrado, libera pendentes com -5 e impede novos
comandos ate reset conjunto das pontas. Isso evita reutilizar um FIFO que pode
conter meio comando. As tentativas nao equivalem a um prazo em milissegundos;
o limite precisa ser aferido com clocks/FIFO/EEPROM reais. Nao ha timeout de
resposta: desconexao apos um comando aceito pode deixar seu PID BLOCKED.
Input ausente nunca bloqueia o escalonador inteiro.

`hw_available()` retorna 1 se RX contem uma palavra e 0 se esta vazio, sem
consumir dados. E a quinta intrinseca, emitida como AVAIL (Type=10, Funct=4,
Rd=resultado, sem argumentos). `poll` consulta disponibilidade antes de cada
`hw_poll()`; nao interpreta nenhum valor recebido como sentinela de vazio.
Todas as palavras de 32 bits sao transportaveis: INPUT e status aceitam o
intervalo signed completo -2147483648..2147483647, incluindo -1/`0xFFFFFFFF`.
Header/status/payload continuam definidos pela fase do parser. Existe um unico
consumidor RX na CPU, sem interrupcao entre a consulta e o consumo.
O dominio da demo de arquivo continua sendo bytes 0..255; receber -1 e valido
no transporte e resulta em -22 na validacao da demo, sem corromper o parser.
`input()` retorna valor ou erro no mesmo `int`, sem um canal separado de errno.
Tokens nao protegem contra respostas atrasadas por um ciclo completo de 256
requisicoes nem contra reset independente. Frames truncados sem timeout
tambem exigem restabelecer a sessao. CRC do SPI e checksum dos bancos EEPROM
pertencem ao dispositivo; nao existe CRC de arquivo calculado neste kernel.

## Filesystem

Sete blocos EEPROM de 64 bytes, expostos pelo Arduino como dispositivo bruto.
Bloco 0 contem quatro registros de dez bytes; blocos 1..4 armazenam o arquivo
do slot correspondente; 5 e 6 ficam reservados. Cada byte ocupa uma palavra
na RAM C-minus. O Arduino nao interpreta nomes ou metadados.

| Offset no registro | Conteudo |
|---|---|
| 0..7 | nome ASCII, 1..7 caracteres, NUL e padding zero |
| 8 | comprimento, 0..64 |
| 9 | usado, 0 ou 1 |

Registro livre tem os dez bytes zero. Nomes aceitam ASCII 33..126, exceto
barra e contrabarra. Bytes 40..63 do bloco 0 sao preservados na montagem e
zerados na formatacao. Mount verifica nomes/padding, duplicatas, comprimentos
e campos de uso; nao formata nem repara midia invalida. `blocks=None` no bench
representa armazenamento ainda nao formatado, retornando -5. Sete blocos zero
representam um filesystem vazio valido.

Um lock cooperativo serializa operacoes; seu dono pode bloquear por I/O sem
parar tarefas alheias. Ha um handle por PID e abertura exclusiva por arquivo.
O handle e o slot 0..3, valido somente para o PID que o abriu. Chamadas fazem
checks de FD, contagem, nome e bytes; o chamador deve fornecer arrays realmente
alocados com a capacidade declarada. Nao ha MMU, isolamento de ponteiros,
protecoes contra codigo arbitrario, overflow de pilha ou chamadas diretas a
helpers internos. `newname` e scratch interno de montagem, sob o lock.

| API C-minus | Resultado/semantica |
|---|---|
| `fs_mount()` | 0 ou erro; recusa handles abertos |
| `fs_format()` | FORMAT explicito e gravacao de metadados zero; recusa handles abertos |
| `file_open(name[], mode)` | slot; mode 0 exige existente, 1 permite criar, sem truncar |
| `file_read(fd, buffer[], count)` | le desde byte zero, retorna min(count, comprimento) |
| `file_write(fd, buffer[], count)` | substitui arquivo inteiro; count 0 trunca, maximo 64 |
| `file_close(fd)` | libera handle; retorna 0 |
| `file_remove(name[])` | remove metadados, sem apagar bloco de dados; retorna 0 |
| `file_rename(name[], replacement[])` | renomeia; destino existente retorna -17 |

Nomes requerem oito palavras acessiveis e padding zero. Buffers precisam de
pelo menos `count` palavras. Read/write nao mantem cursor nem suportam append.
Remove/rename recusam arquivo aberto com -16. Nao existe diretorio hierarquico,
shell textual, loader, permissao por usuario ou execucao de arquivo EEPROM.

Write grava dados e depois comprimento em duas operacoes de bloco. O snapshot
dual-bank do controlador protege cada commit individual, **nao uma transacao
multibloco do filesystem**. Falha/reset entre esses commits pode deixar dados
novos com comprimento antigo. Erros de gravacao invalidam a montagem; nao ha
journal, rollback, recuperacao automatica nem checksum por arquivo. EOF protege
dados antigos apos truncamento, mas remove nao e apagamento seguro.

## Demo e menu

Esta secao descreve `demo.cm`; a nova shell esta em [SHELL.md](SHELL.md).
Recepcao de payloads usa `rxdata[192]`,64palavras porPID, separada de
`blockdata[64]` de transmissao. Uma resposta de outroPID nao sobrescreve
dados do chamador antes que ele retome. A linha da shell usa a regiaoPID2,
rxdata128..191; apenas essa tarefa executa a interpretacao textual.

PID 0 emite 1..4 com yield; PID 1 emite 101..104 com yield. PID 2 solicita
primeiro um byte por INPUT, monta a midia, abre/cria `demo`, emite comprimento
e bytes anteriores e grava o byte recebido. Depois emite 700 antes de cada
comando. Todo input deste baseline pertence ao PID 2; os outros PIDs nao leem.
O bench usa `feed_input(2, valor)`. Na placa, o UNO mostra o PID no prompt de
INPUT e captura uma linha contendo apenas o inteiro, sem PID digitado pelo
usuario. As entradas atendem as solicitacoes em ordem FIFO; o protocolo word
preserva o PID da solicitacao, sempre PID 2 neste baseline.

| Inteiro de comando | Proximas entradas | Saida PID 2 |
|---|---|---|
| 0 | nenhuma | termina, sem novo 700 |
| 1 | byte 0..255 | comprimento/conteudo anterior, resultado da escrita, 700 |
| 2 | confirmacao 12345 | resultado da formatacao, 700 |
| 3 | nenhuma | estados PID 0,1,2, depois 700 |
| 4 | nenhuma | contexto salvo do PID 0: r0..31, PC, link, flags, depois 700 |

Outro comando ou confirmacao invalida retorna -22 e 700. O diagnostico 4 e
um snapshot salvo, nao leitura de registradores vivos nem dos outros PIDs.
No menu, estados normalmente sao 4,4,2: o proprio PID 2 esta executando ao
consultar seu estado. Nao ha comandos de shell para rename/remove; a API C
esta implementada e foi exercitada separadamente.

Com midia previamente zerada e primeiro input 65, as saidas PID 2 sao
`[0,0,1,700]`: mount, tamanho anterior vazio, uma escrita, prompt.
Reiniciando CPU/RAM e preservando apenas EEPROM, input 66 produz
`[0,1,65,1,700]`. EEPROM nova nao formatada produz `[-5,-5,700]`; entradas
`2,12345,1,67,0` formatam explicitamente, executam demo com 67 e terminam.
Essas sequencias permanecem compativeis com `target.verify`.

## Verificacao

Da raiz, em PowerShell, sem gerar artefatos dentro dos arquivos de outro agente:

```powershell
python -B -m operating_system.target.build operating_system/target/kernel.cm --output-dir "$env:TEMP/cminus-kernel-avail"
python -B -m operating_system.target.verify --image "$env:TEMP/cminus-kernel-avail/manifest.json"
```

O builder usa WSL Ubuntu para o front-end e o perfil `CMINUS_SOFTWARE_OS=1`.
Python nessa pipeline e back-end/bench de instrucoes, nao implementacao do SO.
`model.CPU` executa a imagem; `BenchPeripheral` simula somente I/O/blocos.

Com a quinta intrinseca disponivel no compilador/assembler e no bench, ambos
os comandos acima passaram. Testes adicionais passaram para INPUT -1,
-2147483648 e 2147483647, seguidos por comando de estados e nova escrita de
arquivo; status -1 e OUTPUT -1 seguidos por outros quadros; AVAIL repetido
sem consumir RX, retornando 1 com dados e 0 vazio. A API de arquivos tambem
foi reexecutada com a imagem de 3996 palavras. Nao ha valor de payload reservado.

Validacoes locais adicionais no mesmo bench: input ausente com os dois
contadores terminando; reboot preservando somente EEPROM; midia nao formatada
e confirmacao incorreta sem FORMAT; quatro slots/capacidade cheia; nomes
invalidos; bytes/FD/count fora de faixa; read/write 0 e 64; rename/remove;
handles exclusivos; quarto argumento empilhado de `file_io`; RX fragmentado,
TX ocupado, token antigo, byte de bloco invalido, timeout de envio e comandos
3/4. Chamadas de API foram invocadas nos labels C compilados pelo bench,
sem implementar politicas de arquivo em Python. SP minimo observado nos
ensaios de API: PID0=1249, PID1=1505, PID2=1713, kernel=2017. Essas medidas
nao provam seguranca para programas arbitrarios.

O teste de aceitacao acima deve passar com as saidas exatas da demo. Ensaios
fisicos, temporizacao do limite de envio e protecao contra perda de energia
nao foram executados nesta entrega. Evidencias RTL do coordenador devem ser
associadas a imagem/fonte exatas; nao se inferem de um teste do modelo.
