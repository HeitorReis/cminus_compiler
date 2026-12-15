# Primeiro lote preemptivo fisico: retorno fornecido pelo usuario

Origem: transcricao do usuario recebida em2026-11-02. O agente nao realizou
upload nem operou as placas. Imagem anterior a inclusao de `run auto`:
kernel8186/8192, catalogo10, firmware20820flash/1351SRAM.
Checkpoint parcial de fontes/MIF/catalogo/SOF em
`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_preemptivo-primeiro-lote-fontes-imagem/`.
Esse checkpoint nao substitui o backup completo cooperativo.

## Resultado observado

| PID | Programa | Esperado | Recebido |
|---|---|---|---|
|1|soma|55|55|
|2|fat|120|120|
|3|fib|55|55|
|4|primo|1|1|
|5|maior|25|25|
|6|busca|4|4|
|7|bubble|1,2,3,7,8,9|1,2,3,7,8,9|
|8|mdc|6|6|
|9|matriz|100,30|100,30|
|10|carga|4992|4992|

As16 saidas numericas previstas foram recebidas, sem valor divergente ou
codigo de falha mostrado. help/ls/cat/progs funcionaram; ls/cat tambem
durante o lote. Arquivos demo1/teste4 e byteB de demo foram lidos. Isso
nao prova desligamento completo e persistencia nova desta revisao.

O ps foi executado antes das ultimas saidas. PID4/6 ja tinham produzido seus
valores mas ainda estavam prontos para retomar e executar o epilogo/exit;
PID7/8/10 ainda tinham saidas por produzir. Isso e consistente com a
implementacao: output bloqueia para E/S e a tarefa retorna depois para terminar.
Falta outro ps apos a ultima saida para confirmar os dez estados4/exit0.
O ps imprime as linhas sequencialmente e nao e um snapshot atomico global.

WARN SPI_BAD113 representa quadros invalidos em uma janela de monitoramento,
seguida de INFO SPI_RECOVERED. Nao atribuir causa eletrica/reset especifica
somente pelo log. A recuperacao e os resultados corretos nao apagam o aviso;
repeticoes apos estabilizacao ainda exigem diagnostico do enlace.

Ha um defeito de apresentacao: OUTPUT pode entrar entre chunks de32 caracteres
da shell, por exemplo `concluido cOUTPUT...om sucesso`. Ambos sao produtores
validos do mesmo Serial. Isso explica a quebra textual, sem evidenciar retorno
aritmetico incorreto da CPU. Ainda nao ha serializacao de linhas completas
entre saidas numericas e texto da shell; nao declarar esse problema resolvido.

O log demonstra progresso concorrente e bloqueio de entrada localizado. Ele
nao expoe eventos de timer/contexto e sozinho nao prova todos os detalhes da
preempcao; esses mecanismos tem testes de instrucoes/RTL separados.

## Transcricao fornecida

```text
BOOT preempt_os_io 115200
WARN SPI_BAD bad=113 rx=165,90
microOS C- preempt v3
$> PID 0: comando 0 concluido com sucesso
/$ INFO SPI_RECOVERED
help
help ls cat rm cp mv nano ps pwd cd mount format exit mem regs
run nome | run all | progs | send PID valor
$> PID 0: comando 1 concluido com sucesso
/$ ls
demo 1
teste 4
$> PID 0: comando 2 concluido com sucesso
/$ cat demo
B
$> PID 0: comando 3 concluido com sucesso
/$ progs
soma 182
fat 182
fib 194
primo 208
maior 226
busca 223
bubble 265
mdc 197
matriz 236
carga 248
$> PID 0: comando 4 concluido com sucesso
/$ run all
$> PID 0: comando 5 concluido com sucesso
/$ ls
demo 1
teste 4
$> PID 0: comando 6 concluido com sucesso
/$ OUTPUT pid=5 token=1 value=25
OUTPUT pid=7 token=1 value=1
OUTPUT pid=9 token=1 value=100
cat demo
B
$> PID 0: comando 7 concluido com sucesso
/$ OUTPUT pid=7 token=2 value=2
OUTPUT pid=9 token=2 value=30
OUTPUT pid=7 token=3 value=3
send 1 10
OUTPUT pid=7 token=4 value=7
$> PID 0: comando 8 concluido com sucesso
/$ send 2 5
$> PID 0: comando 9 concluido com sucesso
/$ send 3 10
$> PID 0: comando 10 concluido com sucesso
/$ send 4 29
$> PID 0: comando 11 concluido cOUTPUT pid=1 token=1 value=55
om sucesso
/$ OUTPUT pid=2 token=1 value=120
send 6 15
$> PID 0: comando 12 concluido cOUTPUT pid=3 token=1 value=55
om sucesso
/$ OUTPUT pid=4 token=1 value=1
send 8 48
OUTPUT pid=6 token=1 value=4
$> PID 0: comando 13 concluido com sucesso
/$ OUTPUT pid=7 token=5 value=8
send 8 18
$> PID 0: comando 14 concluido com sucesso
/$ ps
$> PID 0: executando
$> PID 1, pai 0: encerrado com sucesso
$> PID 2, pai 0: encerrado com sucesso
$> PID 3, pai 0: encerrado com sucesso
$> PID 4, pai 0: pronto
$> PID 5, pai 0: encerrado com sucesso
$> PID 6, pai 0: pronto
$> PID 7, pai 0: pronto
$> PID 8, pai 0: pronto
$> PID 9, pai 0: encerrado com sucesso
$> PID 10, pai 0: pronto
$> PID 0: comando 15 concluido com sucesso
/$ OUTPUT pid=7 token=6 value=9
OUTPUT pid=8 token=1 value=6
OUTPUT pid=10 token=1 value=4992
```
