---
title: Auditoria e entrega acadêmica autocontida
status: done
created: 2026-11-03
last_updated: 2026-11-20
---

# Primeira auditoria da entrega

Registro desta primeira etapa. A organização atual e a limpeza posterior estão na tarefa05; caminhos antigos nos manifestos preservam a rastreabilidade.

Checkpoint prévio verificado: D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-03_auditoria_200427. ZIP10805entradas SHA256; reference preservada sem exploração e fora ZIP; um lock Quartus ativo não capturado. Git e mudanças locais incluídos. Restaurar em pasta vazia.

Entrega em projeto_final/README.md. Inventário por arquivo, exclusões e hashes em reports/03-sistemas-operacionais/03-auditoria-entrega/. Somente46caches Python comprovados removidos; baselines/checkpoints permanecem nos caminhos originais para não romper referências. Usuário tinha alterações de debriefing/figuras, preservadas. Nenhum commit/push/upload.

Alvo confirmado: PreemptOS_EP4CE10, EP4CE10E22C8, topPreemptOS, P1CS11/MOSI7/SCK2/MISO3. Firmware preempt_os_io com20imagens. Bibliotecas target/build/model/verify e ferramentas compartilhadas continuam dependências, mesmo sendo originárias do cooperativo.

Comandos finais na entrega: make compile images validate firmware quartus rtl clean; Windows python -B delivery.py firmware/quartus/rtl. MODELSIM, ARDUINO_CLI e QUARTUS_SH configuráveis. CDF legado removido só na cópia. Snapshot original permanece separado de builds.

Validação isolada: kernel/catalogo compilados,60testesPASS,frontend limpoPASS,Arduino27724flash1351SRAMPASS,Quartus0erros12avisos,TimeQuest clocksPASS. Detalhes em projeto_final/VALIDACAO.md. Revisão independente encontrou guias antigos/alvos extras/risco misturar catálogo; corrigidos. Pendências físicas atuais mantidas; nenhuma validação física alegada.

Conclusão: RTL automático569bytes/2linhas e interativo884bytes/9linhas PASS exit0; dependências QSF e links locais conferidos.1295fontes/imagens originais e6arquivos do usuário inalterados por SHA256.113arquivos aproximadamente1,94MB antes do fechamento documental. Pendências físicas pertencem à tarefa03, não foram mascaradas nesta entrega.
