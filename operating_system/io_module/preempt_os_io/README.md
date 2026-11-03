# Firmware preemptivo

O catálogo nativo em `catalog.h` é gerado junto com `manifest.json` por
`python -B -m operating_system.preempt.programs`.

`ECHO_TEXT = true` habilita o eco dos caracteres aceitos em linhas de texto,
incluindo um único CRLF antes de liberar a resposta para a FPGA. Desative o
eco local do terminal para evitar caracteres duplicados. Se preferir usar o
eco local, altere `ECHO_TEXT` para `false` e recompile o sketch. Entradas
numéricas mantêm o comportamento anterior.

O firmware somente transporta texto, blocos EEPROM e palavras do catálogo;
a shell e o editor executam em C-minus na FPGA.
