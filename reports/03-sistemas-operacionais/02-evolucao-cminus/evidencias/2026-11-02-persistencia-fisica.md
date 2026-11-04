# Gravacao e recuperacao apos reinicio: evidencia fornecida pelo usuario

Registro de2026-11-02. Origem: Monitor Serial transcrito pelo usuario neste
chat; o agente nao capturou COM, programou placas ou mediu sinais.

O roteiro usou a demo numerica do SO em C-minus na FPGA. O usuario enviou
65, consultou estados, confirmou formatacao com12345 e gravou65. Trechos
relevantes da transcricao (a mensagem original tinha sobreposicoes de copia):

```text
19:31:12.498 -> OUTPUT pid=2 token=3 value=-5
19:31:12.637 -> OUTPUT pid=2 token=4 value=-5
19:31:12.730 -> OUTPUT pid=2 token=5 value=700
19:31:12.824 -> INPUT pid=2 token=6
19:31:37.744 -> OUTPUT pid=2 token=7 value=4
19:31:37.837 -> OUTPUT pid=2 token=8 value=4
19:31:37.930 -> OUTPUT pid=2 token=9 value=2
19:31:38.022 -> OUTPUT pid=2 token=10 value=700
19:31:38.069 -> INPUT pid=2 token=11
19:32:17.804 -> INPUT pid=2 token=12
19:32:34.944 -> OUTPUT pid=2 token=15 value=0
19:32:35.038 -> OUTPUT pid=2 token=16 value=700
19:32:35.131 -> INPUT pid=2 token=17
19:33:13.538 -> INPUT pid=2 token=18
19:33:20.964 -> OUTPUT pid=2 token=21 value=0
19:33:22.741 -> OUTPUT pid=2 token=24 value=1
19:33:22.834 -> OUTPUT pid=2 token=25 value=700
19:33:22.882 -> INPUT pid=2 token=26
```

Depois do roteiro de reinicio e entrada66, usuario informou sucesso e enviou:

```text
19:41:00.215 -> OUTPUT pid=2 token=3 value=0
19:41:01.150 -> OUTPUT pid=2 token=5 value=1
19:41:01.244 -> OUTPUT pid=2 token=6 value=65
19:41:02.974 -> OUTPUT pid=2 token=9 value=1
19:41:03.066 -> OUTPUT pid=2 token=10 value=700
19:41:03.114 -> INPUT pid=2 token=11
```

Interpretacao contra demo.cm: mount0, comprimento anterior1, byte anterior65,
escrita de1byte e retorno ao menu700. Comprova recuperacao do arquivo apos o
reinicio informado e nova escrita. O byte esperado atual e66(B). Nao comprova
corte completo de alimentacao, estabilidade prolongada, todos os registradores
ou a shell textual desenvolvida posteriormente. Esses ensaios continuam separados.
