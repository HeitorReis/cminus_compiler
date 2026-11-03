# E/S do SO C-minus: Arduino UNO e FPGA

Extensao textualv2: [SHELL_CONTRACT.md](SHELL_CONTRACT.md) define op6READLINE,
op7WRITETEXT, op8CONSOLE_INFO e op9READLINE_PROMPT. Os prompts e comandos
pertencem ao C-minus; o UNO recebe bytes/linhas sem conhecer nomes de comandos.
op9 arma a captura antes de mostrar o prompt para nao perder entrada rapida.
As operacoes1..5 e o menu numerico descritos abaixo continuam compativeis.
Uso atual da shell: [SHELL.md](SHELL.md).

Contrato novo, versao 1. Implementacao:
`operating_system/io_module/software_os_io/software_os_io.ino`.
O UNO fornece terminal USB de inteiros e disco de blocos na EEPROM interna.
Filesystem, nomes, diretorios, alocacao e politicas pertencem ao SO C-minus.
Nao ha provider no PC, armazenamento Python nem compatibilidade com protocolos
anteriores. O PC e apenas um terminal serial; o disco persiste sem USB conectado.

## Ligacao e cadencia

Montagem eletrica, conversores, posicoes dos headers e sequencia de
reset: [HARDWARE.md](HARDWARE.md). Upload e operacao do menu:
[USAGE.md](USAGE.md). Esta tabela e um contrato de sinais, nao autoriza
escolher um contato da FPGA. O QSF atual tem SPI virtual e nao e programavel
como revisao fisica qualificada. Em 2026-10-26, os closes permitem definir
P1 11/7/2/3 para CS/MOSI/SCK/MISO. O chip e EP4CE10E22C8N, diferente do QSF
EP4CE6 do baseline. Em2026-11-02 foi criada/compilada a revisao separada
SoftwareOS_EP4CE10 com pinos reais; conversor e ensaio eletrico seguem pendentes.

UNO ATmega328P, 2.048 bytes SRAM, 1.024 bytes EEPROM. Arduino e SPI master;
FPGA e slave. Mode 0 (CPOL=0, CPHA=0), MSB-first por byte, 125.000 Hz.

| UNO | Sinal | Direcao no UNO |
| --- | --- | --- |
| D10 | CS ativo baixo | saida |
| D11 | MOSI | saida |
| D12 | MISO | entrada |
| D13 | SCK | saida |
| GND | referencia comum | - |

Converter D10/D11/D13 de 5 para 3,3 V; retornar MISO por buffer de 3,3 para
5 V em D12. GND comum, sem unir alimentacoes de 5 V. Este contrato nao
atribui pinos fisicos do FPGA. CS fica alto em repouso. A cada 1.000 us, medidos
entre inicios de polls, o Arduino inicia uma transacao de exatamente 8 bytes,
espera 2 us depois de baixar CS e gera 64 pulsos de SCK (512 us de clock).
Nao faz polls de compensacao em rajada se houver atraso. O contador `micros()`
pode dar wrap. O intervalo de 1 ms e uma cadencia de firmware, sem qualificacao
de jitter em hardware. A montagem dos bancos ocorre antes do primeiro poll.

O slave deve capturar o frame TX completo, inclusive ACK/SEQ, na borda de descida
de CS e disponibilizar o primeiro bit antes da primeira borda de subida de SCK.
Somente na borda de subida de CS pode validar e consumir o frame RX completo.
Descartar transacoes curtas/longas; nunca enfileirar durante o deslocamento.
As duas direcoes usam a mesma transacao, com estados capturados antes dela.

## Frame duplex e stop-and-wait

| Byte | Conteudo |
| --- | --- |
| 0 | `0xA5` |
| 1 | `0x5A` |
| 2 | bit 0 VALID, bit 1 ACK, bit 2 SEQ; bits 7..3 obrigatoriamente zero |
| 3..6 | palavra uint32 little-endian, mesmo com VALID=0 |
| 7 | CRC-8 sobre bytes 0..6: polinomio `0x07`, init 0, sem reflexao/xor final |

Nao existe RX_SPACE. O bit ACK confirma a ultima palavra **aceita** na direcao
oposta, independentemente de VALID. ACK e SEQ sao toggles de um bit, nao pulsos.
Cada endpoint mantem um transmissor stop-and-wait e um ultimo SEQ recebido:

1. Reset coordenado: TX SEQ=0, ultimo RX SEQ=0, sem palavra TX pendente.
   Portanto o primeiro envio usa SEQ=1 e o primeiro ACK transmitido e 0.
2. Ao carregar uma nova palavra TX, inverter TX SEQ e manter palavra, SEQ e
   VALID=1 em todos os polls ate receber um frame integro com ACK=TX SEQ.
   O bit ACK local pode mudar durante uma retransmissao.
3. Frame com magic, tamanho, bits reservados ou CRC incorretos nao altera
   estado do protocolo: nem ACK do transmissor, nem entrega/ACK do receptor.
   Somente os contadores e a amostra de diagnostico podem mudar.
4. Em um frame valido, primeiro confirmar a palavra TX que ja estava pendente
   no inicio da transacao, se ACK coincidir com seu SEQ. Nunca aplicar esse ACK
   a uma palavra nova carregada depois da transacao.
5. Com VALID=1 e SEQ diferente do ultimo RX aceito, aceitar a palavra somente
   se houver capacidade local. Depois de entregar/enfileirar exatamente uma
   vez, atualizar ultimo RX SEQ; esse sera o ACK dos frames seguintes.
6. Com VALID=1 e SEQ igual ao ultimo RX aceito, e duplicata: nao entregar de
   novo, continuar ecoando ACK. Sem capacidade, manter o ACK antigo, deixando
   o emissor retransmitir. VALID=0 nunca muda ultimo RX SEQ.
7. Liberar a palavra confirmada e carregar a seguinte com SEQ invertido.
   Nunca desistir por timeout nem avancar a fila sem ACK.

Ha no maximo uma palavra pendente por direcao. Um endpoint deve continuar
clockando/recebendo a outra direcao mesmo se seu TX estiver aguardando ACK.
Uma FIFO RX de uma palavra no FPGA basta se seu ACK so avancar quando a palavra
for realmente enfileirada. O Arduino entrega diretamente ao parser e retem ACK
quando ele nao tem capacidade. Ambos devem consumir respostas enquanto enviam
requests para evitar dependencia circular quando as filas enchem.

Vetor inicial sem dados: `A5 5A 00 00 00 00 00 74`.
CRC-8 de ASCII `123456789` = `F4`.
Palavra `0x12345678` aparece como `78 56 34 12` nos bytes 3..6.

Este protocolo pressupoe frames ordenados e reset coordenado dos dois endpoints.
Nao ha epoch, sincronizacao automatica apos reboot unilateral ou garantia de
exactly-once entre resets. Apos reset, abandonar requests/respostas em voo e
reinicializar ambos os estados de enlace; nao tentar recuperar toggles enviando
frames vazios. Um commit pode ter persistido antes de sua resposta ser recebida:
o SO deve reler o disco e aplicar sua propria recuperacao de filesystem.

## Requests e respostas de palavras

O enlace entrega um stream ordenado de palavras uint32. Headers:

```text
request  = 0xC0000000 | (op << 16) | (pid << 8) | token
response = 0xD0000000 | (op << 16) | (pid << 8) | token
```

`op`, `pid` e `token` tem 8 bits; o byte alto e exatamente C0/D0.
PID pode ser 0..255. Token deve identificar o request em voo; o SO nao deve
reutilizar o mesmo par PID/token antes de consumir sua resposta inteira.
Token e correlacao, nao um cache de deduplicacao de comandos. Retries ocorrem
por palavra no enlace, nao reenviando um request inteiro com novo SEQ.

| op | Request apos header | Response apos header |
| --- | --- | --- |
| 1 INPUT | nada | status; se 0, uma palavra int32 |
| 2 OUTPUT | uma palavra int32 | status |
| 3 READBLOCK | indice uint32 0..6 | status; se 0, 64 palavras uint32 0..255 |
| 4 WRITEBLOCK | indice uint32 0..6, depois exatamente 64 palavras uint32 0..255 | status |
| 5 FORMAT | nada | status |

Cada palavra de payload de disco representa **um byte**, nao quatro bytes.
Bloco tem 64 bytes, disco tem 7 blocos, total 448 bytes logicos.
FORMAT tambem e a inicializacao explicita de EEPROM virgem: zera os 448 bytes.
Nao cria estruturas de filesystem e nao exige argumento adicional.

Status e int32 em complemento de dois: `0` OK, `-5` EIO (`FFFFFFFB`),
`-16` EBUSY (`FFFFFFF0`), `-22` EINVAL (`FFFFFFEA`). Nao ha payload em erros.
Op desconhecido responde EINVAL e tem zero argumentos. Palavra fora de um
request cujo byte alto nao seja C0 e descartada, mas consumida pelo enlace.

Nao intercalar palavras de dois requests. WRITEBLOCK sempre consome todos os
64 payloads antes de responder, mesmo com indice/byte invalido. Magic dentro
de argumento/payload nunca inicia outro request. O parser nao tem timeout;
um request incompleto deve ser concluido ou exigir reset coordenado.

Respostas podem mudar de ordem entre requests: INPUT e commits terminam depois
de comandos imediatos. Cada resposta permanece contigua no stream e conserva
op/PID/token. Ha quatro slots de resposta, cada READ com seu proprio snapshot;
apos concluida, a resposta entra numa FIFO unica. Uma resposta longa nao pode
ser intercalada; depois de confirmada, segue a proxima da FIFO. Slots reservados
para commit ainda nao pronto nao bloqueiam respostas prontas. Quando nao ha
slot, o parser nao aceita a palavra que concluiria o comando e retem ACK.

Um commit por vez. READBLOCK/WRITEBLOCK/FORMAT recebidos enquanto ele esta ativo
respondem EBUSY (WRITE primeiro consome os 64 payloads). Indice/byte invalido
tem prioridade e responde EINVAL. INPUT/OUTPUT continuam sendo atendidos.
WRITE/FORMAT so respondem OK depois de o marcador final terminar de programar.
READ com resposta ja enfileirada preserva seus bytes mesmo se outro WRITE
concluir antes da transmissao dessa resposta.

Exemplos de streams (cada grupo de 8 hex digitos e uma palavra):

```text
OUTPUT PID=2 token=9, valor=-1: C0020209 FFFFFFFF
resposta:                     D0020209 00000000
INPUT PID=1 token=7:           C0010107
resposta para -42:             D0010107 00000000 FFFFFFD6
FORMAT PID=0 token=1:          C0050001
resposta:                     D0050001 00000000
READ bloco 6 PID=3 token=2:    C0030302 00000006
resposta:                     D0030302 00000000 <64 palavras de byte>
```

## Terminal USB

O firmware imprime `BOOT software_os_io 115200` ao iniciar, independentemente
da FPGA. Nao imprime STATUS periodico quando o enlace esta saudavel. A cada
dois segundos avalia os frames recebidos e so registra mudancas de estado:

```text
WARN SPI_BAD bad=3 rx=165,90
WARN SPI_NO_VALID bad=1990 rx=255,255
INFO SPI_RECOVERED
```

Numeros acima sao exemplos. SPI_BAD significa mistura de frames validos e
rejeitados; SPI_NO_VALID significa somente rejeitados. O mesmo estado nao
repete avisos, mesmo se a contagem variar. SPI_RECOVERED aparece uma vez na
primeira janela com somente frames validos apos um erro. Uma janela vazia
nao declara recuperacao. Inicio saudavel fica silencioso apos BOOT.

`bad` conta frames rejeitados na janela, nao um total acumulado. Contadores
saturam em65535. `rx` mostra os dois primeiros bytes do ultimo frame recebido,
que pode ser valido, em decimal. Magic esperado:165,90. Frames idle tambem
sao validos; isso nao comprova execucao do kernel nem recepcao correta de MOSI.
Se faltarem48bytes livres no TX UART, o aviso e adiado preservando contadores
e estado. A avaliacao usa subtracao uint32 de micros para tolerar wrap.
Diagnosticos nao consomem INPUT nem alteram frames ou EEPROM. BOOT confirma
inicializacao do serial, nao conclusao do mount ou enlace ativo.

115200 baud, 8N1. INPUT imprime `INPUT pid=N token=N` e aceita uma linha com
inteiro decimal int32, sinal opcional, espacos/tabs nas extremidades, terminada
por LF ou CR (CRLF conta uma vez). Limites: -2147483648..2147483647.
Linha vazia, overflow ou sintaxe invalida conclui o INPUT com EINVAL, sem valor.
Nao se usa `parseInt`, timeout de leitura ou `String` dinamica.
OUTPUT imprime `OUTPUT pid=N token=N value=I`, com CRLF, e responde OK depois
de enfileirar o texto no UART; isso nao confirma leitura humana no terminal.

Ha quatro INPUTs pendentes separados dos slots de resposta, no maximo um por
PID. Pedido duplicado do mesmo PID ou quinto INPUT responde EBUSY. Linhas sao
atribuidas na ordem FIFO de pedidos, nao por PID digitado. Entrada sem pedido
pendente e descartada ate o fim da linha. O parser trata ate 16 caracteres por
passagem, sem reservar um buffer de linha; se faltarem slots de resposta,
preserva o fim da linha para tentar novamente. O UART do core tem buffer RX
finito: usar entrada interativa, sem enviar um arquivo de texto em rajada.
Nenhum comando de disco e interpretado no USB.

## EEPROM inspecionavel e recuperacao

Dois bancos de 512 bytes: banco 0 em 0..511, banco 1 em 512..1023.
Cada banco usa 8 bytes de header + 448 de payload; os 56 finais nao sao usados
nem escritos. Inteiros multibyte em little-endian.

| Offset no banco | Tamanho | Conteudo |
| --- | --- | --- |
| 0 | 1 | marcador valido `A5`; `00` significa em construcao |
| 1 | 2 | magic ASCII `CB` (`43 42`) |
| 3 | 1 | versao `01` |
| 4 | 2 | geracao uint16 |
| 6 | 2 | CRC-16/CCITT-FALSE |
| 8..455 | 448 | blocos 0..6, contiguos, 64 bytes cada |
| 456..511 | 56 | reservado, ignorado |

CRC-16: polinomio `1021`, init `FFFF`, sem reflexao/xor final. Cobertura:
header offsets 1..5 seguido de payload 8..455; exclui marcador e campo CRC.
Vetor ASCII `123456789` = `29B1`. Endereco de um byte de bloco:
`bank * 512 + 8 + block * 64 + byteIndex`.

No boot, validar magic, versao, marcador e CRC dos dois bancos. Com um valido,
usa-lo. Com dois, seja `delta = uint16(seq1 - seq0)`: banco 1 e mais novo se
`0 < delta < 8000h`; banco 0 se `delta > 8000h`. Wrap FFFF -> 0000 e valido.
Delta `8000h` e ambiguo: EIO. Geracoes iguais so sao aceitas se CRC e payload
forem identicos; escolher banco 0. Mesma geracao com dados diferentes e EIO.
Sem banco utilizavel (inclusive EEPROM toda FF), READ/WRITE retornam EIO;
boot e leituras nao alteram a EEPROM. FORMAT explicito e a unica recuperacao.
CRC valida snapshots na montagem e o novo snapshot e verificado antes do commit;
nao e um ECC nem uma garantia contra colisoes arbitrarias de corrupcao.

Ordem do commit, incluindo FORMAT:

1. Preparar snapshot de 448 bytes em SRAM, copiando o banco ativo e substituindo
   um bloco, ou zerando tudo para FORMAT. Calcular CRC incrementalmente.
2. Escolher banco inativo, geracao ativa+1 modulo 65536. Na primeira formatacao,
   banco 0 e geracao 1. Se ambos validos forem ambiguos, FORMAT escolhe banco 0
   com geracao do banco 1+1, garantindo escolha inequivoca no proximo boot.
3. Gravar `00` no marcador do destino, esperar EEPROM ficar pronta e verificar
   que o marcador realmente e `00`. So entao modificar header/payload destino.
4. Gravar bytes 1..455 com `EEPROM.update`, um por passagem, sempre verificando
   `eeprom_is_ready()` antes de ler/programar. Nunca invalidar o banco anterior.
5. Esperar a ultima programacao e comparar todos os bytes 1..455 com o snapshot.
   Divergencia termina com EIO e conserva o banco ativo anterior.
6. Programar marcador `A5` **por ultimo**, esperar conclusao e verificar marcador.
   So entao publicar novo banco/geracao em RAM e concluir a resposta com OK.

Preparacao e verificacao processam ate 8 bytes por passagem; nao ha espera
ocupada de milissegundos pela EEPROM. SPI e terminal seguem sendo atendidos.
Um snapshot pode exigir ate 457 programacoes de byte (invalidacao + 455 bytes
de corpo + publicacao); bytes iguais sao poupados por `update`. Latencia maxima
de commit e da ordem de segundos, conforme programacao da EEPROM; nao e um
WRITE de 1 ms. Desgaste e concentrado nos dois marcadores, sem wear leveling.

Com corte antes do marcador final, o banco anterior continua montavel. Corte
durante invalidacao nao pode misturar corpo novo com marcador antigo, pois o
corpo so e escrito depois de confirmar invalidacao completa. Corte durante a
publicacao pode deixar marcador invalido (usar anterior) ou A5 (snapshot ja
inteiro). No primeiro FORMAT interrompido pode continuar nao existindo banco
valido: retorna EIO ate repetir FORMAT. Essas propriedades pressupoem que a
falha afeta no maximo o byte em programacao e nao altera o outro banco; brownout
e comportamento eletrico real precisam de ensaio de placa.

## Build, limites e verificacao

Toolchain local existente: Arduino AVR core 1.8.8, Arduino CLI e YAML em
`operating_system/build/toolchain/`. Executar da raiz, PowerShell:

```powershell
& operating_system/build/toolchain/cli/arduino-cli.exe compile --config-file operating_system/build/toolchain/arduino-cli.yaml --fqbn arduino:avr:uno --build-path "$env:TEMP/cminus-software-os-io-build" operating_system/io_module/software_os_io
python -B -m unittest discover -s operating_system/target/tests -p test_io_protocol.py -v
```

Build UNO com E/S textualv2 verificado:7.728/32.256 bytes flash;1.095/2.048 bytes
SRAM estatica,953 bytes restantes para pilha/locais. O ELF e os HEX ficam no build-path acima.
Nao ha alocacao dinamica; ha um snapshot de 448 bytes, staging de WRITE de 64,
quatro respostas com payload proprio de 64 e quatro INPUTs pendentes.
`static_assert(sizeof(Device) <= 1400)` reserva espaco para core e pilha;
o valor do compilador inclui os buffers seriais do core. Os 953 bytes livres
nao sao uma medicao do pior uso de pilha em execucao.

Os testes compilam o proprio `.ino` com g++ (`-Wall -Wextra -Werror`), usando
shims temporarios de hardware, e executam em host/WSL Ubuntu. Nao implementam
um provider do SO. Cobrem CRC, estado inicial, todos os bits corrompidos de frame,
ACK perdido, retransmissoes duplex, backpressure, FIFO, quatro INPUTs, limites
int32/CRLF, sete blocos, snapshot READ, erros de gravacao, polling durante EEPROM
ocupada, wrap de contador/geracao, deteccao de corrupcao em cada byte de banco,
ambiguidades e interrupcoes em cada byte programado de WRITE/FORMAT, incluindo
todos os 256 valores possiveis de marcador interrompido. Tambem cobrem o primeiro
FORMAT sem banco anterior. Nao foi executado upload, corte fisico de energia ou
ensaio com o transporte FPGA; o coordenador deve implementa-lo conforme acima.
