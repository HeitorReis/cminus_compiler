# Primeira leitura pela shell fisica: evidencia do usuario

Registro de2026-11-02. Fonte: transcricao do Monitor Serial fornecida pelo
usuario, que informou funcionamento dos comandos. O agente nao operou COM,
Programmer ou placas. As linhas digitadas nao aparecem na captura; a associacao
help/ls/cat demo/ps segue o roteiro e as respostas, nao uma captura de teclado.

```text
21:06:50.755 -> BOOT software_os_io 115200
21:06:50.802 -> OUTPUT pid=0 token=1 value=1
21:06:50.849 -> OUTPUT pid=1 token=1 value=101
21:06:52.065 -> OUTPUT pid=0 token=2 value=2
21:06:52.113 -> OUTPUT pid=1 token=2 value=102
21:06:52.815 -> microOS C- shell v2
21:06:52.815 -> ok
21:06:53.277 -> /$ OUTPUT pid=0 token=3 value=3
21:06:53.417 -> OUTPUT pid=1 token=3 value=103
21:06:53.559 -> OUTPUT pid=0 token=4 value=4
21:06:53.604 -> OUTPUT pid=1 token=4 value=104
21:07:12.318 -> help ls cat rm cp mv nano ps pwd cd mount format exit mem regs
21:07:13.018 -> ok
21:07:13.814 -> /$ demo 1
21:07:28.882 -> ok
21:07:29.304 -> /$ B
21:07:44.373 -> ok
21:07:44.796 -> /$ 0 4
21:07:58.287 -> 1 4
21:07:58.287 -> 2 2
21:07:58.287 -> ok
21:07:58.660 -> /$
```

Evidencia: banner da shell, montagem sem erro informado, lista de comandos,
arquivo demo com1byte, leitura de B(66), estados0/1encerrados e2executando.
Tarefas0/1 continuaram depois do primeiro prompt. Nao ha avisos SPI no trecho;
isso nao substitui ensaio eletrico, de longa duracao ou de interrupcao de energia.
Nao inferir latencia de execucao pelos intervalos sem timestamps do teclado.
pwd nao tem resposta / isolada neste trecho e permanece sem evidencia propria.

Edicao, copia, renomeacao, remocao e reinicio/desligamento com arquivos da
shell ainda aguardam teste fisico. Melhoria solicitada: ps com PID e estado
por extenso na FPGA; o numero4 atual e um estado, nao um PID adicional.
