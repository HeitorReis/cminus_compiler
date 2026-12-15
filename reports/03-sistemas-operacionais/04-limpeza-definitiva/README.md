# Limpeza e organização —2026-11-03

Excluídos3404arquivos (302.93MiB) nesta etapa, além dos46caches da primeira auditoria. Movidos208arquivos. operacoes.json registra caminho, motivo, tamanho e hash de cada exclusão, além do mapa completo de movimentações.

Checkpoint recuperável: D:\LocalVSCodes\cminus_compiler\.local\checkpoints\cminus_compiler\2026-11-03_auditoria_204439.10949entradas ZIP verificadas por SHA256, incluindo alterações locais e projeto_final. reference/ ficou preservada no lugar sem exploração e fora do ZIP; um lock ativo Quartus não foi copiado. Restaurar em diretório vazio. Git e backups não foram reescritos.

Removidos: implementação descontinuada de SO/serviços/arquivos no PC, seus testes e firmware/HDL exclusivos; produtos de compilação e simulação antigos; caches de instalação já instalada; tentativa de fit reprovada. Mantidos: compiler/codegen Python, modelos de instruções e periféricos target/preempt e bibliotecas compartilhadas que suportam o SO C-minus. Compatibilidade de encoding microos=True no compilador permanece coberta por testes; retirá-la seria alteração funcional adicional, não exclusão de diretórios.

Versões numeradas: versoes/01-processador-e-compilador;02-so-cooperativo-cminus;03-so-preemptivo-cminus;04-preemptivo-atual. Relatórios agrupados por disciplina em reports/01,02,03. Planejamentos e relatórios anteriores preservados. Manifestos/CSV da primeira auditoria permanecem como capturas históricas; usar operacoes.json para converter os caminhos antigos.

Quartus estava aberto no projeto PreemptOS_EP4CE10. db/ e incremental_db ativos foram mantidos. Imagem, QSF, SDC, fontes e memórias atuais foram conferidos contra checkpoint:42arquivos críticos idênticos. Revisão independente confirmou todas as dependências dos QSF ativos e snapshots;24hashes de fontes/MIF por snapshot;13SOFs históricos preservados. Guias e memória ativa foram atualizados, sem reconstituir procedimentos removidos. Conteúdo do usuário preservado; diferenças documentais limitadas a caminhos ou finais de linha.

Verificações desta etapa:60testes preemptivos PASS em67,310s;71testes target PASS em26,326s;assembler_regressions PASS, todos exit0. Dependências QSF e links dos documentos afetados conferidos. Nenhuma alteração no HDL sintetizável atual; síntese/RTL físicos não foram repetidos nesta limpeza. Builds Arduino/Quartus e RTL da entrega anterior continuam evidência anterior, não novas execuções. Nenhum upload, commit ou push.

13produtos do compilador foram recriados pelos testes; são saídas novas de validação, não fontes restauradas. O fechamento desta etapa está em verificacao-final.json.
