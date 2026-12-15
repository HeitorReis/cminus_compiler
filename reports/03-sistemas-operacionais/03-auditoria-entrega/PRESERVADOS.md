# Mapa de preservação e retorno

Os caminhos existentes foram mantidos para evitar romper scripts. O inventário CSV registra a decisão por arquivo. Não distribuir estas versões junto da entrega atual.

| Local | Papel |
|---|---|
| operating_system/preempt + preempt_os_io + PreemptOS_EP4CE10 | Perfil atual; seleção autocontida em projeto_final |
| operating_system/target + software_os_io + SoftwareOS_Shell_EP4CE10 | Baseline cooperativo; target também fornece bibliotecas ativas ao preemptivo |
| operating_system/kernel.py, services.py, storage e testes raiz | Protótipo anterior, preservado para histórico |
| processor/Processor, outros QPF/EP4CE6 e projetos universitários | Outras configurações, não programar como substitutas do perfil selecionado |
| preempt_fit_timing, preempt_fit_final | Congelamentos anteriores; não equivalem ao kernel atual |
| preempt_fit_verified | Tentativa com timing reprovado; não usar seu SOF |
| software_os_*_output, output_files, *_build | Imagens/relatórios de perfis e validações anteriores; preservados, não apagados como cache genérico |
| reports/compilador-cminus-2025, reports/processador-arm-2024-2 | Documentação acadêmica anterior preservada |
| reference/ | Material externo/legado preservado sem exploração |

Checkpoints externos anteriores registrados na memória:

- D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_205147_shell-cooperativa-validada (workspace anterior).
- D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_preemptivo-primeiro-lote-fontes-imagem (parcial, primeiro lote físico).
- D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-03_auditoria_200427 (workspace anterior a esta auditoria; manifesto e10805entradas verificadas).

Não restaurar por cima do workspace. Extrair em diretório vazio e conferir os hashes. Nenhum checkpoint contém EEPROM física ou estado vivo da FPGA. O checkpoint desta auditoria exclui reference/ e um lock ativo documentado.
