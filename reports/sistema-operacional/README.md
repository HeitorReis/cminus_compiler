# Sistema Operacional

O perfil atual e o SO em C-minus na FPGA RZ301 EP4CE6E22C8, com
`SoftwareOS.qpf`, modulo UNO `software_os_io.ino` e PC somente como terminal
serial textual. Kernel, escalonamento e sistema de arquivos ficam na FPGA;
o UNO oferece E/S e disco de blocos em EEPROM.

## Guias atuais

- [Implementacao, compilacao e validacao](../../operating_system/target/README.md).
- [Uso e comandos](../../operating_system/target/USAGE.md).
- [Montagem FPGA-UNO](../../operating_system/target/HARDWARE.md).
- [Resumo de ligacoes e pendencias fisicas](planejamento/guia-hardware.md).

Closes de 2026-10-26 permitem selecionar P1 11/7/2/3 para CS/MOSI/SCK/MISO.
O chip e EP4CE10E22C8N. O novo projeto SoftwareOS_EP4CE10 foi criado e
compilado em2026-11-02 com pinos reais e timing interno aprovado. O baseline
SoftwareOS continua EP4CE6/virtual: nao programar seu SOF. Conferencia eletrica
e SPI externo continuam pendentes; seguir o [roteiro WSL/Quartus](../../operating_system/target/PASSO_A_PASSO_WSL.md).

## Relatorios e historico

- [Correcao arquitetural: antes/depois e arquivos envolvidos](relatorio-correcao-arquitetura.md).
- [Relatorio tecnico consolidado](relatorio-final/).
- [Planejamento resumido](planejamento/resumido/) e [estudo detalhado](planejamento/detalhado/).
- [Rastreabilidade das evidencias historicas](relatorio-final/documentacao/rastreabilidade.md).
- [Indice anterior e contexto do prototipo](README-historico.md).
- [Guia de hardware do prototipo anterior](planejamento/guia-hardware-historico.md).

Os planejamentos e relatos anteriores preservam propostas e evidencias da
epoca; os procedimentos atuais sao os guias de `operating_system/target/`
indicados acima. A organizacao dos demais materiais esta no
[indice de relatorios](../README.md).
