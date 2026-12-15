# Organização dos artefatos locais — 2026-11-20

`D:/LocalVSCodes/` reúne projetos independentes. Arquivos auxiliares do
`cminus_compiler` que haviam sido gravados diretamente nessa pasta foram
recolhidos para `cminus_compiler/.local/`.

## Movimentação

| Origem em LocalVSCodes | Destino dentro de cminus_compiler |
| --- | --- |
| `_checkpoints/` | `.local/checkpoints/` |
| `_auditoria_arduino_build/` | `.local/auditorias/_auditoria_arduino_build/` |
| `_auditoria_isolada_20261103/` | `.local/auditorias/_auditoria_isolada_20261103/` |
| `_entrega_sem_testes_20261103/` | `.local/auditorias/_entrega_sem_testes_20261103/` |
| 28 arquivos soltos de scripts, planos, logs e apontadores | `.local/historico-organizacao/`, mantendo seus nomes |

Mapa das 32 movimentações: [movimentos.json](movimentos.json). O inventário por
arquivo, com SHA-256, está em `.local/migracao-localvscodes-2026-11-20.json`.

## Verificação

- 556 arquivos; aproximadamente 1.773 MiB preservados.
- SHA-256 e tamanho de cada arquivo conferidos antes e depois.
- Nenhuma origem movida permaneceu em `D:/LocalVSCodes/`.
- Nenhum arquivo solto permaneceu nessa raiz: somente 19 pastas de projetos.
- As pastas dos demais projetos não foram movidas nem editadas.
- Checkpoints, ZIPs, scripts e logs históricos não foram reescritos.
- Caminhos de recuperação atualizados na documentação e na memória do projeto.
- `.local/` ignorada pelo Git; fora da entrega `projeto_final/`.

Não foram executados scripts históricos, builds, programação de dispositivos,
commit ou push. A estrutura canônica do compilador, SO e hardware foi mantida.

## Regra permanente

Criar artefatos do trabalho dentro do projeto correspondente. Usar `.local/`
para checkpoints e materiais locais; excluir `.local/` de novos backups.
Entregas e relatórios compartilhados continuam nos caminhos canônicos.
Não criar scripts, logs ou cópias de trabalho diretamente em `D:/LocalVSCodes/`.
