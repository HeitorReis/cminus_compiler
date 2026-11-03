# Arquitetura e contratos

## Pipeline

1. `compiler/main.c` coordena o front-end.
2. `compiler/parser/lexer.l` produz tokens; `compiler/parser/parser.y` reconhece
   a gramática e constrói a AST.
3. `compiler/src/` mantém AST, estado de análise, tabela de símbolos, escopos,
   análise semântica e geração de IR.
4. `compiler/docs/generated/intermediate/semantic/ir/generated_IR.txt` é o
   contrato textual entre o front-end C e o back-end Python.
5. `compiler/codegen/codegen.py` e auxiliares transformam IR em assembly.
6. `compiler/codegen/assembler.py` resolve rótulos, codifica instruções e gera
   palavras de máquina.
7. `tools/run_machine_code.py` simula o comportamento atual do processador para
   diagnóstico; o RTL real fica sob `processor/`.

## Donos por tipo de mudança

- Tokens, comentários e literais: `compiler/parser/lexer.l`.
- Gramática, precedência e construção inicial da AST:
  `compiler/parser/parser.y`.
- Forma e impressão da AST: `compiler/src/syntax_tree.c` e `.h`.
- Declarações, escopos, tipos e chamadas: `compiler/src/semantic.c`, tabela de
  símbolos e estado de análise em `compiler/src/`.
- Forma e emissão de IR: `compiler/src/ir.c`, `.h` e pontos emissores na análise
  semântica.
- Lowering, registradores e assembly: `compiler/codegen/`.
- Campos binários, labels e validação de instrução:
  `compiler/codegen/assembler.py` e `compiler/codegen/constants.py`.
- Semântica executável de código de máquina: `tools/run_machine_code.py` e RTL
  correspondente sob `processor/`.
- Geração/seleção de ROM: `tools/generate_mif.py`, alvos no
  `compiler/Makefile` e arquivos MIF do processador.

## Interfaces que exigem mudança coordenada

- Alterar a sintaxe pode exigir lexer, parser, AST, semântica e fixtures.
- Alterar uma operação de IR pode exigir emissor C, parser/lowering Python e
  testes ponta a ponta.
- Alterar assembly ou encoding pode exigir gerador, assembler, simulador,
  documentação de campos e RTL.
- Alterar caminhos de artefatos requer revisar `compiler/Makefile`, scripts em
  `tools/`, documentação e configurações do editor.

## Fontes e produtos

São fontes: arquivos sob `compiler/parser/`, `compiler/src/`,
`compiler/codegen/`, scripts em `tools/`, fixtures em
`compiler/docs/input/cminus/` e RTL mantido em `processor/`.

São produtos ou diagnósticos: `compiler/build/`, `compiler/bin/`,
`compiler/parser.output`, `compiler/parser.gv` e
`compiler/docs/generated/`. Use-os para observar resultados, não como local
primário de correção.

## Perfil SO em C-minus (requisito corrigido)

O kernel atual e `operating_system/target/kernel.cm`, compilado com
`CMINUS_SOFTWARE_OS=1`, `generate_assembly(..., software_os=True)` e
`FullCode(..., software_os=True)`. Yield, input/output e arquivos sao funcoes
C-minus normais; apenas hw_switch/hw_poll/hw_available/hw_send/hw_entry sao
intrinsecos. Uma ROM contem kernel e tres funcoes de tarefa, com RAM shared.
O hardware e o datapath original `integrated.v` com SOFTWARE_OS=1, RAM2048x32
e mecanismos de contexto/filas. Nao escolhe o proximo processo.
Arduino mantem terminal e blocos EEPROM; PC nao atende servicos de arquivos.
Python target/model.py e somente bench de instrucoes/periferico.
Contrato atual: [target/CONTRACT.md](../../../../operating_system/target/CONTRACT.md).
Desde2026-11-02 o builder compoe kernel.cm + demo.cm ou shell.cm + scheduler.cm.
--console shell usa ROM8192 e build-shell; numerico preserva ROM4096/build.
shell.cm interpreta texto e edita arquivos na CPUFPGA; Arduino so fornece E/S
op6..9. RXbulk tem64palavras porPID, separado de TX. Shell fisica usa
SoftwareOS_Shell_EP4CE10.qpf; baselineEP4CE6 e virtual. Sem novos intrinsecos/ISA.

## Perfil C-minus preemptivo

Antes de usar esse historico, considerar tambem o novo perfil **preemptivo**
em [preempt/CONTRACT.md](../../../../operating_system/preempt/CONTRACT.md).
Kernel/shell/loader/fork continuam C-minus na CPU original; Arduino fornece
dez imagens nativas PROGMEM, caracteres e blocos. PREEMPT_OS e opt-in:
ARM/MAP/INSTALL/TRAP/CAUSE, LIT compacto so no kernel, origem de usuario8192,
ROM8192/RAM3072/cache512, dez slots96 palavras e contexto35. Nao ampliar
esses tamanhos sem novo fit:46/46 M9K usados na EP4CE10. Compilador antigo
mantem defaults. Referencias de validacao: preempt/VALIDATION.md e scripts
run_preempt_os_rtl.py/run_preempt_kernel.py. Nao confundir modeloPython com SO.
Catalogo ampliado:20 imagens,0..9 interativas e10..19 automaticas de
preempt/programs_auto/*.cm; ainda dez slots ativos. `run all` e `run auto`
selecionam por inicio. Arrays identicos PROGMEM compartilham flash sem
compartilhar dados mutaveis dos processos. O runner RTL possui --auto.

## Perfil microOS cooperativo anterior (prototipo rejeitado)

`operating_system/build.py` habilita o front-end com `CMINUS_MICROOS=1` e o
back-end/assembler com `microos=True`. O assembler exporta codigo e imagem de
dados separados; cada tarefa usa PC e dados locais. O nucleo novo esta em
`processor/Processor_home_testing/modules/microos_core.v`, com contexto bancado,
RAM particionada e SYS voluntario. O modelo correspondente e
`operating_system/kernel.py`; o runner legado rejeita Type=10.

`operating_system/services.py` serve console/arquivos no PC atraves da ponte
UNO USB/SPI. Isso nao e um sistema de arquivos executando na CPU FPGA nem um
backend SD. O contrato canonico esta em
[operating_system/CONTRACT.md](../../../../operating_system/CONTRACT.md).
Imagens geradas e diagnosticos nao devem ser corrigidos manualmente.
