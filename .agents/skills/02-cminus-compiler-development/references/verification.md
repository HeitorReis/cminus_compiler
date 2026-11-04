# Verificação por alcance

Execute comandos a partir da raiz do repositório, salvo indicação contrária.
Antes e depois, observe `git status --short`, pois vários fluxos atualizam
artefatos em `compiler/docs/generated/`. Não descarte alterações do usuário para
limpar resultados.

## Seleção mínima

- Mudança em lexer, parser, AST, tabela de símbolos, semântica ou IR:
  `make -C compiler test_analysis`.
- Build isolado do front-end: `make -C compiler bin/c-c`.
- Mudança no assembler: `python3 compiler/codegen/assembler_regressions.py`.
- Mudança integrada no back-end: compile uma fixture focada com
  `make -C compiler run TEST=<nome>` e inspecione os diagnósticos relevantes.
- Mudança na codificação ou semântica de instruções: além do teste focado, rode
  o simulador com `python3 tools/run_machine_code.py <arquivo> --trace`.
- Mudança transversal na pipeline: `make -C compiler run_all complete`.
- Mudança nos dez programas usados no FPGA, ROM ou integração correspondente:
  `make -C compiler run_selected_10_diagnostics`.
- Mudança na geração de MIF: gere os casos com `make -C compiler generate_mif`
  e valide tamanho, largura e programa selecionado antes de envolver Quartus.

## Verificação do SO C-minus

Perfil ativo: operating_system/preempt. Executar `python -B -m unittest discover -s operating_system/preempt -q`.
Suporte e baseline cooperativo: `python -B -m unittest discover -s operating_system/target -q`.
Builders: `python -B -m operating_system.preempt.build` e `python -B -m operating_system.preempt.programs`.
RTL: `python tools/run_preempt_os_rtl.py`, `python tools/run_preempt_kernel.py` e `python tools/run_preempt_kernel.py --auto`.
Modelo Python é bancada de instruções e dispositivos; kernel/shell/escalonador/política de arquivos executam em C-minus.
Verificar clocks reais CPU e CLOCK_50 no TimeQuest. Simulação, fit e ensaio físico são verificações distintas.

## Evidência na entrega

Informe o comando exato, código de saída e resumo do que ele prova. Separe
falhas introduzidas pela mudança de falhas preexistentes ou limitações do
ambiente.

## Pacote acadêmico autocontido

`projeto_final/README.md` é a entrada da entrega preemptiva EP4CE10. Na raiz
copiada: `make compile images firmware quartus clean`.
Windows: `python -B delivery.py firmware` ou `quartus`, com
ARDUINO_CLI/QUARTUS_SH configuráveis. Nenhum build programa placas.
`programacao_original/` preserva SOF/MIF/catalogo congelados; ao reprogramar
esse SOF, usar explicitamente seu catalog.h. Builds novos não prometem
identidade binária. Alterações futuras nas fontes canônicas exigem regenerar
a entrega e repetir validação isolada; o pacote é snapshot, não nova origem.
Inventário, preservação e hashes: `reports/03-sistemas-operacionais/03-auditoria-entrega/`.

Por decisão do usuário, projeto_final não distribui suites de teste,simuladores,
modelos ou evidências de auditoria. A infraestrutura de verificação fica no
repositório canônico; preservar somente bibliotecas de build no pacote.
