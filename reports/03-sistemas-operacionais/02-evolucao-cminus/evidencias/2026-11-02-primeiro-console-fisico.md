# Primeiro console FPGA-UNO: transcricao fornecida pelo usuario

Registro em 2026-11-02. Fonte: texto do Monitor Serial enviado pelo usuario
neste chat; nao foi capturado por ferramenta do agente. A primeira linha
chegou com prefixo de horario incompleto e foi preservada assim. O trecho
recebido contem uma lacuna entre19:11:50 e19:12:16; nao reconstruir linhas.

Contexto informado: FPGA EP4CE10 com kernel C-minus e modulo software_os_io
no UNO, apos o usuario corrigir uma conexao incorreta nao identificada.

```text
66 -> BOOT software_os_io 115200
19:11:46.166 -> OUTPUT pid=0 token=1 value=1
19:11:46.262 -> OUTPUT pid=1 token=1 value=101
19:11:46.307 -> INPUT pid=2 token=1
19:11:46.400 -> OUTPUT pid=0 token=2 value=2
19:11:46.495 -> OUTPUT pid=1 token=2 value=102
19:11:46.636 -> OUTPUT pid=0 token=3 value=3
19:11:46.683 -> OUTPUT pid=1 token=3 value=103
19:11:46.822 -> OUTPUT pid=0 token=4 value=4
19:11:46.916 -> OUTPUT pid=1 token=4 value=104
19:11:48.182 -> STATUS ok=1987 bad=0 rx=165,90
19:11:50.148 -> STATUS ok=1988 bad=0 rx=165,90

19:12:16.157 -> STATUS ok=1988 bad=0 rx=165,90
19:12:18.166 -> STATUS ok=1988 bad=0 rx=165,90
19:12:20.175 -> STATUS ok=1988 bad=0 rx=165,90
19:12:22.185 -> STATUS ok=1988 bad=0 rx=165,90
19:12:24.150 -> STATUS ok=1988 bad=0 rx=165,90
19:12:26.069 -> OUTPUT pid=2 token=3 value=-5
19:12:26.164 -> STATUS ok=1988 bad=0 rx=165,90
19:12:26.210 -> OUTPUT pid=2 token=4 value=-5
19:12:26.304 -> OUTPUT pid=2 token=5 value=700
19:12:26.398 -> INPUT pid=2 token=6
19:12:28.177 -> STATUS ok=1988 bad=0 rx=165,90
19:12:30.144 -> STATUS ok=1989 bad=0 rx=165,90
19:12:32.149 -> STATUS ok=1989 bad=0 rx=165,90
19:12:34.160 -> STATUS ok=1989 bad=0 rx=165,90
```

## Interpretacao limitada ao trecho

- PIDs0/1 continuam seus contadores depois de INPUT doPID2, consistente com
  yield/bloqueio cooperativos do kernel compilado. As contagens foram preservadas.
- bad0 nas janelas apresentadas: frames recebidos validos nesse ensaio, nao
  certificacao de margem eletrica para qualquer cabo/tensao/temperatura.
- Dois retornos-5: fs_mount e demo retornam erro de I/O/volume indisponivel.
  EEPROM virgem ou invalida e uma possibilidade; nao prova defeito fisico.
- 700 e o proximo INPUT correspondem ao menu ativo. Nao ha neste trecho
  confirmacao de formatacao, escrita ou persistencia fisica de arquivo.

Este registro complementa os testes de modelo/RTL, nao os substitui e nao
autoriza marcar todos os criterios de aceite fisico como concluidos.
