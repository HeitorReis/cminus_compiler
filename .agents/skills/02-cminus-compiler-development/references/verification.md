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

## Regras de escalonamento

Para o SO C-minus atual, usar os comandos em
[target/README.md](../../../../operating_system/target/README.md): build de
kernel.cm, target.verify, suite target, run_software_os_kernel.py,
run_software_os_rtl.py e run_software_os_spi.py. Nao atribuir os resultados
do prototipo microOS abaixo a essa arquitetura. Verificar fit/timing atual,
incluindo existencia real do clock CPU no TimeQuest, alem de slacks.

Para o perfil microOS, executar a partir da raiz:

- `python -B -m operating_system.build`: fontes estaticas C-minus -> imagens
  separadas ROM/RAM e manifesto; no Windows usa WSL Ubuntu por padrao.
- `python -B -m unittest discover -s operating_system/tests -v`: modelo,
  compilador, contexto, servicos, MicroFS e transporte. Inclui recompilacao
  dos dez programas legados para verificar mudancas compartilhadas no codegen.
- `python -B -m operating_system.verify`: quatro demos integradas, bloqueio
  sem impedir pares e persistencia de arquivo em disco temporario.
- `python tools/run_microos_rtl.py`: ModelSim e comparacao de trace, contextos
  e RAM com Python; `--fit` acrescenta Quartus EP4CE6 com SPI virtual.
- `python tools/run_microos_spi_tests.py`: testes RTL de quadros/PHY SPI.

Portas virtuais e timing interno aprovados nao qualificam pinagem nem SOF
para placa. O ensaio fisico exige QSF com conectores e niveis comprovados.

- Comece por uma fixture pequena que isole o defeito.
- Rode regressão do estágio modificado antes da regressão ponta a ponta.
- Uma mudança de contrato só está validada quando pelo menos um produtor e um
  consumidor foram exercitados juntos.
- Compilação Quartus, programação da placa e interação física são validações
  próprias. Não alegue que foram executadas quando apenas o simulador Python foi
  usado.
- Se uma ferramenta opcional não existir, registre o teste como não executado e
  continue com as verificações independentes disponíveis.

## Evidência na entrega

Informe o comando exato, código de saída e resumo do que ele prova. Separe
falhas introduzidas pela mudança de falhas preexistentes ou limitações do
ambiente.
