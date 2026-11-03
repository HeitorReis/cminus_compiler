# Evidencias de validacao

> Evidencias historicas do prototipo com escalonador RTL/provider PC, nao do
> kernel C-minus atual. Resultados atuais: [target/VALIDATION.md](target/VALIDATION.md).
> Uso: [target/USAGE.md](target/USAGE.md). Ligacoes e bancada ainda pendente:
> [target/HARDWARE.md](target/HARDWARE.md).

Data: 2026-10-13. Workspace com mudancas locais preservadas; nao houve commit,
programacao de placa nem acesso a reference/. As evidencias abaixo se referem
ao perfil microOS e aos comandos realmente executados.

| Verificacao | Resultado |
|---|---|
| python -B -m unittest discover -s operating_system/tests -v | 103 testes, exit0 |
| python -B compiler/codegen/assembler_regressions.py | PASS, exit0 |
| WSL make -C compiler test_analysis | Seis casos PASS, exit0; VPP opcional ausente/skip |
| python -B -m operating_system.verify | Quatro demos, 280 passos, bloqueio e persistencia PASS |
| Terminal --script programs/console-demo.txt | Contadores, entrada -17, ps/regs/mem, demo com AB e newline, fsck PASS |
| python -B tools/run_microos_rtl.py --fit | Cinco imagens ModelSim equivalentes a Python e fit aprovado |
| Wrapper physical-mode em ModelSim | Reset deterministico e MISO tri-state com VIRTUAL_SPI=0 PASS |
| python -B tools/run_microos_spi_tests.py | PHY/mock: 49 transacoes; startup/diagnosticos e E2E: 306 transacoes PASS |
| Arduino CLI compile --fqbn arduino:avr:uno | 3024 bytes flash, 386/2048 bytes RAM global, exit0; sem upload |
| quartus_pgm --auto | Exit1,213013: cabo de programacao nao detectado |

Depois da ultima mudanca de limpeza de descritores no reset, a suite completa
foi repetida: 103 testes passaram em 23.795 segundos. O verificador tambem
passou novamente com as quatro demos, 280 passos e o mesmo manifesto.

## Demonstracao funcional

- counter1: 1,2,3,4; counter2: 101,102,103,104.
- inputworker permanece BLOQUEADO enquanto os pares terminam; depois recebe
  -17 e produz -17,2 (getpid). Nenhum quantum forcou troca de tarefa.
- filedemo cria demo, grava AB e newline, fecha, abre e le os tres bytes.
  MicroFS remonta a imagem e fsck confirma integridade.
- ModelSim compara trace/efeitos, flags, 140 palavras de contexto e 896 de RAM
  por imagem. Imagens e efeitos: directed 99, faults 5, division 28, localPC 10
  e demos 280. Casos incluem bounds, stack, signo/divisao e retornos locais.
- E2E SPI executa 19 completions, 46 retries em cache e rejeita 20 tokens;
  confirma quatro tarefas terminadas e o bloqueio seletivo. Provider de bench
  e deterministico; nao e o firmware UNO nem persistencia real no FPGA.

## Quartus

Quartus Lite 20.1.1; Cyclone IV E EP4CE6E22C8, quatro portas SPI virtuais.
Fit final: 6102/6272 LEs (97%), 3275 registradores, 200704/276480 bits de memoria
(73%), 6/30 multiplicadores de 9 bits. Timing CLOCK_50 de 20 ns: folga minima
de setup 3.826 ns, de hold 0.186 ns, TNS 0. Quatro cadeias de sincronizacao com duas
etapas. Os warnings restantes sao registrados no log; IO externo virtual e
reset nao constituem qualificacao fisica. Area tem pouca margem.

Logs em processor/Processor_home_testing/microos_build/ e
operating_system/build/spi-e2e-review/. Imagens e relatorio acceptance.json
em operating_system/build/. Esses produtos sao regeneraveis e ignorados.

## Limites e pendencias

O kernel de escalonamento/contextos e RTL; console/MicroFS sao um provider no
PC via UNO. Sem SD, carregamento dinamico, preempcao ou fronteira privilegiada.
Falhas de storage nao formatam automaticamente; fsck diagnostica, nao repara.

Ainda faltam esquema/revisao fisica da RZ301, mapeamento de quatro GPIOs,
conversores de nivel identificados, QSF fisico com VIRTUAL_SPI=0 e ensaio de
placa. O SOF virtual nao deve ser programado. O guia final detalha a montagem
conhecida e essas pendencias sem inventar terminais.
