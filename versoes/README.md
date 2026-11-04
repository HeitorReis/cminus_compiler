# Versões preservadas

A numeração indica a progressão técnica confirmada. Datas de edição ajudam a ordenar; não comprovam por si só uma entrega ou teste físico.

| Ordem | Marco | Conteúdo e local |
|---|---|---|
| 01 | Processador e compilador anteriores ao SO | Arquivo Quartus e dez SOFs em [01-processador-e-compilador](01-processador-e-compilador/README.md). Fontes de processador ainda em processor/Processor, necessárias aos alvos legados do Makefile. Relatórios por disciplina em reports/01 e reports/02. |
| 02 | SO cooperativo em C-minus | [02-so-cooperativo-cminus](02-so-cooperativo-cminus/README.md): console numérico e shell. Fontes e suporte compartilhado permanecem em operating_system/target. |
| 03 | Evolução inicial preemptiva em C-minus | [03-so-preemptivo-cminus](03-so-preemptivo-cminus/README.md): fontes intermediárias e snapshot com timing aprovado. |
| 04 | Preemptivo atual,20imagens | [04-preemptivo-atual](04-preemptivo-atual/README.md): aponta para fontes ativas e entrega autocontida; evita duplicar código. |

reference/ permanece intacta na raiz como material de consulta, fora de builds e da entrega. Planejamentos foram mantidos em reports/03-sistemas-operacionais/01-preparacao/planejamento/. Toolchains instaladas ficam em operating_system/build/toolchain, sem entrar na entrega. Os checkpoints completos ficam fora deste repositório.
