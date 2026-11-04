# Sistema operacional C-minus na FPGA

Perfil atual: [preemptivo](preempt/README.md), vinte imagens, run all/run auto, projeto PreemptOS_EP4CE10 e firmware preempt_os_io. Kernel, shell, carregador, escalonador, fork e política de arquivos são executados pela CPU FPGA em C-minus. Arduino fornece terminal, EEPROM e catálogo; PC compila/programa e serve de terminal.

[Entrega autocontida](../projeto_final/README.md). [Comandos](preempt/COMMANDS.md). [Versões preservadas](../versoes/README.md). [Documentação por disciplina](../reports/README.md).

operating_system/target contém o baseline cooperativo C-minus e suporte compartilhado ao perfil atual. Seus modelos Python simulam instruções/periféricos para teste. Não interpretar essas bibliotecas como um SO executado no PC. Backend Python em compiler/codegen também é necessário à compilação.

A revisão atual deve ser usada com seu firmware/SOF correspondente e a montagem documentada em preempt/README.md. Não programar a placa EP4CE10 usando projetos EP4CE6/EP4CE115.
