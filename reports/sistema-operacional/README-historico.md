# Historico: documento anterior

> Arquivo historico preservado durante a revisao documental de 2026-10-16.
> O texto abaixo e um retrato anterior, incluindo instrucoes, links e resultados
> da epoca; nao e guia de uso ou montagem atual. Consulte a
> [entrada atual](README.md) para o perfil SoftwareOS, kernel C-minus e modulo UNO.
> Nao usar este historico para escolher firmware, ligacoes ou SOF.

---

# Sistema Operacional

**Correcao de requisito em 2026-10-14:** o SO deve executar em C-minus na FPGA,
com modulo E/S no Arduino e PC somente terminal. O perfil anterior de kernel
RTL/provider Python foi rejeitado. Consulte o
[estado da implementacao corrigida](../../operating_system/target/README.md).
Guia de montagem atual: [SO C-minus e modulo UNO](../../operating_system/target/HARDWARE.md).
Log da correcao por funcao: [antes/depois e arquivos envolvidos](relatorio-correcao-arquitetura.md).

Guias praticos para desenvolver e montar a primeira versao cooperativa:

- [Equipe de agentes e criterios de entrega](planejamento/equipe-agentes.md).
- [Guia de hardware, ligacoes e testes de bancada](planejamento/guia-hardware.md).
- [Log funcional de alteracoes: antes/depois e arquivos envolvidos](relatorio-alteracoes-microos.md).

O guia distingue a entrada legacy 0 a 7 do console/disco implementado no
perfil microOS e registra os conectores ainda pendentes de confirmacao.

A implementacao opt-in atual esta em `operating_system/` e no perfil RTL
`MicroOS` do projeto home. Ela usa escalonador RTL e provider MicroFS no PC
via UNO; os planejamentos LaTeX abaixo preservam a proposta anterior, que
incluia MicroFS no nucleo e backend SD. Consulte o
[contrato implementado](../../operating_system/CONTRACT.md) para o comportamento atual.

Este diretório mantém três documentos independentes sobre o microOS:

- `relatorio-final/`: relatório técnico consolidado do processador ARM-like,
  do compilador C- e das lacunas para o Sistema Operacional;
- `planejamento/resumido/`: entrega oficial concisa da etapa de planejamento;
- `planejamento/detalhado/`: estudo técnico ampliado, mantido como versão
  separada e sem compartilhar arquivos com a entrega resumida.

Em cada documento, `fonte/` contém o projeto LaTeX e `entrega/` contém apenas o
PDF. A matriz que relaciona o relatório final às evidências históricas está em
`relatorio-final/documentacao/rastreabilidade.md`.

Os materiais anteriores usados como evidência permanecem isolados em
`reports/compilador-cminus-2025/` e `reports/processador-arm-2024-2/`. Consulte
`reports/README.md` para a árvore completa e os comandos de compilação.
