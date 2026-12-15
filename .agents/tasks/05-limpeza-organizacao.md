---
title: Limpeza e versões da entrega
status: done
created: 2026-11-03
last_updated: 2026-11-20
---

# Organização atual

Operações completas: reports/03-sistemas-operacionais/04-limpeza-definitiva/README.md.3404exclusões (~303MiB),208movimentos. Checkpoint prévio10949entradas verificadas: D:\LocalVSCodes\cminus_compiler\.local\checkpoints\cminus_compiler\2026-11-03_auditoria_204439. reference preservada sem exploração. Git/backups não foram reescritos.

Versões numeradas em versoes/README.md; relatórios por disciplina em reports/README.md. Atual: kernel C-minus preemptivo na FPGA EP4CE10, firmware preempt_os_io, entrega projeto_final. Bibliotecas target e modelos Python são suporte/testes ativos; não mover em bloco. Toolchains instaladas preservadas. Caches Quartus da sessão ativa preservados.

Validação posterior:60testes preempt,71target e assemblerPASS. Dependências dos QSFs, snapshots e links migrados conferidos por revisão independente.42arquivos críticos do hardware/imagens atuais idênticos ao checkpoint. Conteúdo do usuário preservado. Nenhum commit/push/programação física. Pendências físicas permanecem na tarefa03.

## Artefatos locais recolhidos em 2026-11-20

Quatro pastas e 28 arquivos auxiliares antes soltos em D:/LocalVSCodes foram
movidos para `.local/` deste projeto. Os 556 arquivos tiveram tamanho e SHA-256
conferidos antes/depois. A raiz LocalVSCodes ficou somente com 19 projetos.
Checkpoints ficam em `.local/checkpoints/cminus_compiler/`; cópias de auditoria
em `.local/auditorias/`; scripts e logs antigos em `.local/historico-organizacao/`.
Registro em reports/03-sistemas-operacionais/07-organizacao-local/README.md.
`.local/` é ignorada pelo Git e deve ficar fora de novos backups. Scripts antigos
são somente histórico, não rotinas a executar novamente. Não houve novo teste
funcional ou ensaio físico nesta organização.
