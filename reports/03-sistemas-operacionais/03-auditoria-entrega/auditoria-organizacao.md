# Auditoria de organização — 2026-11-03

Escopo: leitura do workspace D:/LocalVSCodes/cminus_compiler; nenhuma alteração, movimentação ou exclusão no repositório. reference/ não foi listada, pesquisada ou lida. Inventário orientado a uma cópia final limpa, não a uma poda imediata do workspace de desenvolvimento. Não foram executados testes/builds; resultados históricos abaixo continuam sendo evidência documental.

## Estado e fontes de verdade

- Git status observado: reports/sistema-operacional/debriefing/01-visao-geral.md modificado; reports/sistema-operacional/debriefing/figuras/ não versionado. Preservar ambos.
- Memória consultada: AGENTS.md; .agents/tasks/INDEX.md; tarefas 02 e 03; skills de memória e compilador.
- Perfil final atual: operating_system/preempt/ + preempt_os_io.ino + PreemptOS_EP4CE10.qpf. target/ é baseline cooperativo, mas contém bibliotecas ativamente importadas pelo perfil atual: não é removível em bloco.
- reports/sistema-operacional/README.md está defasado: anuncia SoftwareOS como atual, enquanto operating_system/README.md e preempt/README.md já apontam revisão preemptiva. Não usá-lo sozinho para selecionar entrega.
- Evidência pendente documentada: ensaio físico run auto, ps final interativo e persistência após poweroff. Não transformar passes modelo/RTL/fit em aceitação física completa.

## Classificação

| Caminho | Classe | Tratamento recomendado |
|---|---|---|
| compiler/main.c, parser/, src/, codegen/, Makefile | Fontes/ferramenta de compilação | Manter; kernel e catálogo dependem do compilador |
| compiler/docs/input/cminus/ | Entradas editáveis | Manter os dez programas canônicos e fixtures para regressão |
| compiler/docs/documentation/ | Documentação técnica | Manter como documentação do compilador; processor_branch_audit é contextual, não roteiro físico atual |
| compiler/build/, bin/c-c, docs/generated/ | Gerados | Reproduzíveis; excluir da distribuição fonte, exceto artefatos selecionados com propósito explícito |
| operating_system/preempt/ | Implementação atual, testes, modelo e documentação | Manter; programs_auto contém fontes editáveis |
| operating_system/preempt/build/ | ROM/RAM/assembly/manifest gerados | Manter snapshot final para reconstrução/Quartus e hashes; não tratar como fonte |
| operating_system/target/ | Baseline cooperativo + suporte compartilhado ativo | Não arquivar/remover em bloco: preempt importa build, model e verify |
| operating_system/{kernel,services,console,transport,build,verify}.py, storage/, tests/, programs/ | Protótipo anterior e infraestrutura de teste | Histórico funcional; avaliar imports/transitividade antes de excluir qualquer arquivo |
| operating_system/io_module/preempt_os_io/preempt_os_io.ino | Firmware atual UNO | Fonte final; deve acompanhar catálogo correspondente |
| operating_system/io_module/preempt_os_io/{catalog.h,manifest.json} | Gerados do catálogo | Distribuir junto do sketch; catalog.h é necessário para upload Arduino |
| operating_system/io_module/software_os_io/ | Firmware cooperativo | Histórico/retorno; não misturar com SOF preemptivo |
| processor/Processor_home_testing/PreemptOS*.{v,qpf,qsf}, SoftwareOS.v, SoftwareOS.sdc, integrated.v, mux_write_in_reg.v, modules/ | Hardware atual e compartilhado | Selecionar por dependências do QSF; SoftwareOS.v e SDC são dependências ativas de PreemptOS_EP4CE10.qsf |
| processor/Processor_home_testing/tests/ | Benches e validação | Manter junto de ferramentas que os invocam |
| processor/Processor_home_testing/preempt_os_ep4ce10_output/ | Entrega FPGA atual + relatórios gerados | Preservar SOF, delivery_sha256.json e relatórios de fit/STA essenciais |
| processor/Processor_home_testing/preempt_fit_timing/ | Snapshot histórico de fit anterior | Arquivar separado; documentação diz que não corresponde ao kernel automático atual |
| processor/Processor_home_testing/preempt_fit_verified/ | Tentativa timing reprovado | Nunca apresentar como entrega; remover só após guardar evidência necessária |
| processor/Processor_home_testing/{db,incremental_db}/ | Cache Quartus | Dispensável após fechar ferramentas, mantendo fontes e imagem final |
| processor/Processor_home_testing/*_build/ | Trabalhos gerados de simulação/fit | Não confundir com fontes; preservar resumos/logs necessários antes de limpar |
| processor/Processor/ | Projeto anterior/universitário | Fora da entrega física doméstica; pode seguir em histórico, sem exclusão automática |
| reports/sistema-operacional/debriefing/ | Explicação atual e inventário rastreável | Manter; CSV contém caminhos/linhas/hashes capturados, dependentes do layout atual |
| reports/sistema-operacional/evidencias/ | Evidência física | Manter integralmente |
| reports/sistema-operacional/relatorio-final/ | Fonte LaTeX, figuras, bibliografia e PDF | Manter fonte e entrega; revisão textual deve distinguir estado atual de propostas |
| reports/sistema-operacional/planejamento/ | Planejamento e guias | Guia atual necessário; versões anteriores são histórico/proposta |
| reports/{compilador-cminus-2025,processador-arm-2024-2}/ | Relatórios históricos | Não necessários ao build; preservar em histórico quando citados como evidência |
| tools/run_preempt_{kernel,os_rtl}.py | Validação atual no PC | Manter; não executam kernel do produto físico |
| tools/run_machine_code.py | Modelo ISA, utilitários e vetores | Dependência ativa de preempt/model e runner |
| tools/run_software_os_rtl.py | Ferramenta do baseline também reutilizada | Dependência ativa: HOME, MODELSIM e MODULES importados pelo runner preemptivo |
| tools/run_software_os_*.py, run_microos_*.py | Validação baseline/protótipo | Avaliar por suíte; não são SO executado na FPGA |
| tools/generate_vpp_analysis_diagram.py | Gerador documental | Opcional na entrega final, necessário ao alvo make generate_analysis_vpp |
| .agents/, AGENTS.md | Governança e memória | Úteis no repositório de desenvolvimento; opcionais no pacote de execução |
| .vscode/, .claude/ | Preferências locais | Fora do pacote final; não apagar configurações pessoais automaticamente |
| .codex-remote-attachments/ | Anexos locais | Dois JPG de 155791 bytes cada com mesmo nome; não foi validada identidade por hash nem uso documental, portanto não declarar duplicatas apagáveis |
| .git/ | Histórico Git | Preservar no workspace; pode ser omitido de pacote de entrega |

## Conteúdo mínimo recomendado de projeto_final

Criar como cópia nova, preservando estrutura relativa. Evitar mover fontes até resolver importações e caminhos. Não foi criada nenhuma pasta de entrega nesta auditoria.

1. README único com perfil PreemptOS_EP4CE10, par firmware/SOF, comandos de build/test, ferramentas externas e estado real das evidências.
2. compiler/: fontes C/Flex/Bison/Python, Makefile, documentação pertinente e entradas canônicas (ao menos 01 a 10; para manter regressão, levar todas as fixtures).
3. operating_system/preempt/: fontes .cm/.py/.json, programs_auto, testes e guias; operating_system/__init__.py; suporte de target e suas dependências transitivas. A alternativa mais segura e pequena em trabalho é levar target/ inteiro sem seus builds/caches.
4. operating_system/io_module/preempt_os_io/: sketch, catalog.h, manifest.json, README. Catálogo gerado é parte do par programável e não deve ser omitido.
5. processor/Processor_home_testing/: PreemptOS_EP4CE10.qpf/qsf, arquivos Verilog e SDC listados no QSF, módulos e benches utilizados. O QSF aponta ROM_MIF e DATA_MIF para ../../operating_system/preempt/build/{rom,ram}.mif: incluir esse snapshot ou regenerá-lo antes de compilar.
6. Imagens finais: preempt/build/{rom,ram}.{mif,hex}, manifest.json e image.asm; SOF atual e delivery_sha256.json; relatórios fit/STA/map e pinout que sustentam validação. Separar visualmente entrega programável de fontes, mas sem quebrar caminhos QSF sem revisão.
7. tools/: runners preemptivos e dependências transitivas, incluindo run_machine_code.py e run_software_os_rtl.py; ferramentas de regressão do compilador se mantidos seus alvos Make.
8. reports/sistema-operacional/: debriefing/figuras/CSV, evidencias, relatório final fonte+PDF, documentos de arquitetura relevantes e guia físico. Planejamentos/históricos podem ir em historico/ dentro do pacote, mas links precisarão de revisão.

## Resíduos que podem ser excluídos de uma cópia final

- Todos os __pycache__/ e *.pyc (caches Python).
- compiler/build/ e compiler/bin/c-c, reconstruídos por make bin/c-c; não excluir executável se a intenção for uma entrega binária sem toolchain.
- Temporários LaTeX .aux/.log/.toc/.fls/.fdb_latexmk/.synctex.gz etc.; PDFs, fontes .tex/.bib e figuras não são resíduos.
- db/ e incremental_db/ do Quartus e bibliotecas work/ de ModelSim, após encerrar os programas; são caches reconstruíveis.
- Saídas temporárias de simulação e análises em compiler/docs/generated e *_build/, após preservar resultados finais que sustentam o relatório.

O termo reproduzível não garante reprodução binária idêntica: a tarefa registra reordenação de spills do backend; preservar snapshot SOF/MIF/catalog/hashes atualmente aceitos. Não remover os snapshots finais sob a justificativa genérica de serem gerados.

## Dependências que bloqueiam uma reorganização ingênua

- preempt/build.py -> target/build.py -> compiler/codegen e frontend C; target/model.py -> outras partes do suporte: investigar transitividade antes de recortar.
- preempt/programs.py -> target/build.py + compiler/docs/input/cminus/01..10 e preempt/programs_auto.
- preempt/model.py -> target/model.py + tools/run_machine_code.py.
- tools/run_preempt_kernel.py -> target/verify.py + tools/run_software_os_rtl.py + catálogo/manifest e imagens geradas.
- QSF -> SoftwareOS.v, SoftwareOS.sdc, módulos compartilhados e caminhos relativos para MIF do preempt/build.
- tools/run_software_os_rtl.py usa instalação fixa D:/intelFPGA/20.1; não empacotar Quartus/ModelSim como se fossem fontes do projeto.
- CSV de inventário, Markdown e LaTeX contêm links/caminhos/hashes: copiar árvore intacta primeiro; renomear exige revisão de referências e novo manifesto, sem substituir evidência histórica.
