---
title: Implementar microOS cooperativo e interface Arduino
status: active
created: 2026-10-13
last_updated: 2026-11-02
---

# MicroOS cooperativo

## Objetivo

Correcao obrigatoria de 2026-10-14: kernel/escalonador/filesystem em C-minus
compilado para o processador original na FPGA, Arduino como modulo E/S e
disco, PC apenas terminal. O prototipo de escalonamento RTL/MicroFS no PC
abaixo nao atende o requisito e fica como evidencia historica/testes.
Contrato da correcao: operating_system/target/CONTRACT.md.

Executar processos sem preempcao (baseline: tres tarefas), preservar contexto, bloquear I/O
sem parar tarefas prontas, oferecer console Arduino e disco persistente com
arquivos, validar a pipeline e entregar o guia de montagem ao final.

## Criterios de aceite

- Programas compilados executam e alternam por yield, bloqueio e termino.
- Registradores, link, flags, PC e particoes nao se confundem entre tarefas.
- Console bidirecional e servicos de arquivos tratam entradas/erros/limites.
- Testes reproduziveis de modelo e RTL; ensaio fisico registrado separadamente.
- Guia final informa conectores reais ou identifica precisamente o que falta.

## Contexto confirmado

- UNO R3 informado pelo usuario; alvo inicial RZ301 EP4CE6E22C8.
- Perfil universitario EP4CE115F29C7 possui wrapper e pinagem distintos.
- Firmware anterior envia apenas 0..7; IN bruto bloqueia o processador.
- Ha mudancas locais preexistentes em skills, reports, AGENTS.md e gitignore.

## Correcao implementada em 2026-10-14

- Kernel real C-minus em operating_system/target/kernel.cm: escalonamento,
  tres tarefas, contexto, bloqueio, metadados e operacoes de arquivos.
- Original integrated.v estendido opt-in SOFTWARE_OS; sem escalonador RTL.
  CTX transfere o contexto escolhido em C-minus. RX/TX/AVAIL sao nao bloqueantes.
- Builder com perfil proprio, ROM3996/4096 e dados estaticos548/1024.
  Corrigidos globais antes de desvios, chamadas e literais acima de endereco511.
- Modulo UNO com terminal USB e sete blocos EEPROM64bytes, bancos redundantes.
  PC apenas terminal. Quatro arquivos64bytes, nomes7caracteres, um handle/PID.
- Aceite CPUmodelo e kernel ModelSim passaram com input bloqueado, pares
  terminando e persistencia apos reboot. INPUT-1 foi testado sem perder palavra.
- Resultados atuais em operating_system/target/VALIDATION.md e guia corrigido
  em operating_system/target/HARDWARE.md. Nao reutilizar fit do prototipo anterior.

## Progresso do prototipo anterior (historico, nao atende a disciplina)

- Contratos em operating_system/CONTRACT.md: SYS opt-in, PC local por tarefa,
  RAM1024x32, particoes224, contexto completo e transporte CRC/seq/token.
- Implementados builder C-minus, modelo/escalonador, servicos, console, disco
  MicroFS persistente, firmware UNO e RTL home separado do projeto legacy.
- `python -B -m unittest discover -s operating_system/tests -v`: 103 testes
  passaram; inclui recompilacao dos dez programas legados em diretorios temporarios.
- `python -B -m operating_system.verify`: quatro demos aprovadas, entrada
  bloqueada enquanto pares terminam; arquivo demo com AB e newline persiste.
- ModelSim core: compara trace, 140 palavras de contexto e 896 de RAM com Python.
- `python -B tools/run_microos_spi_tests.py`: 49 transacoes e integracao
  SPI com quatro programas reais aprovadas. Firmware UNO compila (386 bytes RAM).
- Fit EP4CE6 virtual aprovado: 6102/6272 LEs (97%), 200704/276480 bits RAM
  (73%), folgas de setup 3.826 ns e hold 0.186 ns em 50 MHz. Quatro cadeias sincronizadoras
  identificadas; SPI virtual nao qualifica IO real nem autoriza programar SOF.
- E2E SPI: 306 transacoes, 105 comandos, 19 completions, 46 retries em cache e
  20 tokens rejeitados; quatro demos TERMINATED e buffers de arquivo conferidos.
- Wrapper VIRTUAL_SPI=0 passou teste ModelSim de MISO em alta impedancia com CS alto.
- Revisao independente encontrou e corrigiu spill/operandos vivos, argumentos
  aninhados, errno Windows, reaper e validacao por perfil; regressao reproduz os casos.

## Decisoes

- Fechamento de 2026-10-15: perfil atual e SO C-minus no datapath original,
  com modulo E/S/blocos EEPROM no UNO e PC somente terminal.
- Para atender timing, DIV iterativo somente no perfil SOFTWARE_OS;
  compartilhamento do mux Rh e bypass de STORE/desvio sem mudar a ISA.
- Fit interno virtual passou: 3457/6272 LEs,196608/276480 bits RAM,
  setup0.058ns base/1.826ns CPU, holdmin0.166ns. Restricoes CPU auditadas.
  Margem pequena; nao autoriza programacao ou I/O fisico.
- Verificacao final:43 testes do alvo e103 anteriores PASS; kernel ModelSim
  dois boots118ctx com persistencia; divisor216casos e handshake/reset emcinco
  clocks. Runner --fit exit0 com auditoria no_clock0 eCPU/base presentes.

### Decisoes historicas do prototipo anterior

- Relatorio funcional de alteracoes publicado em
  reports/sistema-operacional/relatorio-alteracoes-microos.md em 2026-10-14:
  compara antes/depois por finalidade, identifica arquivos e separa mudancas
  preexistentes. Elaboracao documental, sem novos ensaios de hardware.

- Escalonador no RTL; provider de console/MicroFS no PC atraves do UNO.
  Nao alegar que MicroFS roda na CPU FPGA ou que SD foi implementado.
- SYS e imagens ROM estaticas; arquivos do disco nao sao executaveis dinamicos.
- Perfil microOS separado preserva legado, incluindo defeitos de clocks/RAM
  que nao devem ser confundidos com os invariantes do novo nucleo.
- Guia final entregue apos os testes; entradas SPI permanecem virtuais ate validar o pinout real.

## Pendencias de bancada

- Revisao documental de 2026-10-16: novo target/USAGE.md e guia HARDWARE.md
  fio a fio, conversao e inicializacao; indices apontam ao perfil SoftwareOS,
  roteiros anteriores preservados como historicos. Sem mudanca em codigo.
  Build do kernel e compile UNO repetidos com sucesso; flags CLI e links
  conferidos. Revisao independente eliminou receita nao validada de OE e
  pull-ups: exigir conversor real identificado e sequenciamento seguro.
- Closes de 2026-10-26 superam a foto geral anterior: chip EP4CE10E22C8N e
  serigrafias P1/P2/P3 legiveis. Copias em target/images/. HARDWARE.md seleciona
  P1: CS PIN11 (col3superior), MOSI PIN7 (col4superior), SCK PIN2 (col5superior),
  MISO PIN3 (col5inferior), GND extremo direito. Numeros sao rotulos de redes,
  nao indices do header; colunas incluem5V/3V3. Compartilham LCD/J4: manter
  semLCD. Conferencia visual independente e QSF sem colisoes nesses pinos.
  Verificados202 links locais/ancoras em20docs e git diff --check. Fotos
  preservadas sem alteracao; nenhuma compilacao/gravacao fisica nesta revisao.
- Em 2026-11-02 criados SoftwareOS_EP4CE10.qpf/qsf sem alterar baseline
  EP4CE6/virtual. DeviceEP4CE10E22C8, VIRTUAL_SPI=0, mapaP1 e MIFs do kernel.
  Quartus20.1.1 compile exit0:3469/10320LEs,196608/423936bits,zero virtualpins,
  setupmin0.551ns/holdmin0.166ns;12warnings, sem timingfailinterno. Paths externos
  SPI permanecemfalsepath. Sem ensaio eletrico ou programacaoFPGA.
  Auditoria TimeQuest adicional passou:no_clock0,clocksnaoignorados,UCP0.
  WSLPython3 build/verifyPASS. Revisao independente confirmou MIF/HEX/manifesto,
  GPIOs e parametros. Novo PASSO_A_PASSO_WSL.md inclui projeto/SOF e pausa
  antes deStart para revisao eletrica da montagem.
- Usuario forneceu log de upload software_os_io.ino pelaCOM9:6560bytes escritos
  e verificados. Trata-se de evidencia fornecida pelo usuario, nao ensaio do
  agente nem testeSPI. COM9 pertence aquela sessao; nao fixar porta global.
- Usuario informou Start do Programmer concluido e depois monitor serial
  vazio. Foto real da protoboard foi enviada apos correcao do esquema;
  nao permite confirmar todas as linhas/valores por inspecao. Falha fisica
  ainda nao localizada.
- Firmware ganhou BOOT e STATUS2s(contadoresvalidos/invalidos e rx0/rx1), sem
  mudar frames/kernel/EEPROM. Usuario apresentou BOOT/STATUS da nova versao.
  44testes alvo WSLPASS; AVR6992flash/1088SRAM. Diagnostico UNOisolado no roteiro
  WSL, seguido de reset coordenado e regravacaoSOF se perdeu alimentacao.
  Nenhum upload/aberturaCOM/ensaiofisico foi feito pelo agente.
- Antes da correcao, usuario relatou~400framesvalidos/~1580invalidos por2s.
  Loopback UNO D11-D12 semFPGA:1988validos/0invalidos/rx165,90, tres janelas.
  Isso nao certifica GPIO/retorno de3,3V da FPGA nem diagnostica causa eletrica.
- Usuario confirmou multimetro e reportou resistencia/continuidade e depois
  tensoes DC normais nos divisores/GND, sem valores numericos registrados.
  MISO direto continua sem garantia de margem de datasheet.
- Preparado sketch temporario io_module/voltage_check para DC, separado do
  firmwareSO: D10/D11/D13altos no boot, comandos0/1, D12entrada sem pull-up.
  CompilacaoUNO passou:2056flash/190SRAM. Sem SPI ou gravacaoEEPROM; usuario
  deve carregar com FPGA fora do circuito e restaurar software_os_io ao fim.
- Usuario corrigiu uma conexao incorreta(nao disse qual). Novas janelas de
  STATUS:1988validos/0invalidos/rx165,90. Trace seguinte apresenta OUTPUT0/1
  1..4/101..104 depois deINPUT2pendente, mount/demo=-5 e menu700 ativo.
  Transcricao preservada em reports/sistema-operacional/evidencias/
  2026-11-02-primeiro-console-fisico.md, fonte usuario, nao captura do agente.
  Demonstra escalonamento/E/S neste ensaio; ainda sem escrita/persistenciafisica.
- `quartus_pgm --auto`: cabo de programacao nao detectado (213013).
  Portas COM consultadas sao Bluetooth; nenhum UNO identificado nesse momento.

## Entrega textual e evidencias atuais (2026-11-02)

- Usuario comprovou formatacao0, escrita1 e recuperacao65 apos reinicio,
  seguida de escrita66:0,1,65,1,700. Evidencia usuario em reports/
  sistema-operacional/evidencias/2026-11-02-persistencia-fisica.md. Nao e
  teste do agente nem corte completo de energia.
- Diretriz permanente desta tarefa: interpretacao de comandos, politicas de
  processos/memoria/arquivos e edicao executam no C-minusFPGA. Arduino apenas
  E/S textual/blocos; PC apenas terminal. Nao foi necessaria excecao delegada.
- kernel.cm nucleo comum, demo.cm ou shell.cm tarefa2, scheduler.cm main.
  --console shell seleciona ROM8192/build-shell; numerico ROM4096/build.
  Shell8032palavras/981dados; demo4068palavras/742dados. ISA/RAM2048 inalteradas.
- Shell oferece help/ls/cat/rm/cp/mv/nano/ps/pwd/cd/mount/format/exit/mem/regs.
  Raiz unica,4arquivos64bytes,7caracteres/nome. nano e editor por linhas,
  semGNU/ANSI. mem apenas metadata64palavras; regs contexto salvoPID0.
- Revisao corrigiu corrida prompt/captura(op9atomico), respostasbulk porPID
  (rxdata192 separadoTX) e perda de edicao em erro de salvamento. Ocupacao
  de outra entrada retornaEBUSY, shell cedeCPU/retry sem bloquearparserSPI.
- Imagem fisica nova: SoftwareOS_Shell_EP4CE10.qpf/qsf, mesmoP1/chip, wrapper
  ROM_ADDR_WIDTH13 default12preservado. Fitfinal e RTL registrados em
  target/VALIDATION.md. STANDARD FIT resolveu setup inicial-0.125ns sem
  mudarSDC/ISA/clock. Agente nao fez upload nem programou as placas.
- Verificacao final:71testesWSLPASS(28firmware/9shell), AVR7728flash/1095SRAM,
  ModelSim shell179bytesconsole/448diskiguais ao modelo, demo2bootsPASS e
  regressaoPHYPASS. Quartus0erros/12avisos,3454LEs/327680bits, setup0.321ns
  e2.024ns/holdmin0.165ns, auditclocksPASS.108links locais/15docsPASS.

## Melhorias solicitadas, sem alterar o codigo antes dos testes

- Resultado com origem: usuario quer "$> ok pid X". O ok atual vem de
  sh_result em shell.cm, emitido peloPID2, e confirma a operacao anterior da
  shell, nao todos os processos nem saude global. Formar prefixo/PID no
  C-minus com current[0], nunca fixar2 ou decodificar ok no Arduino. Para
  mount/format o PID identifica solicitante/emissor; a operacao afeta volume
  compartilhado. BOOT e avisosSPI do UNO nao devem receber PID ficticio.
  Registrar junto das demais melhorias de apresentacao para depois dos testes.
- ps deve mostrar, por exemplo, "pid 0: encerrada", "pid 1: encerrada",
  "pid 2: executando", com READY/pronta e BLOCKED/bloqueada igualmente
  legiveis. A interpretacao/formacao dessas mensagens pertence ao C-minus,
  preservando Arduino como E/S. Usuario pediu somente anotar por enquanto.
- Eco textual: mostrar a linha recebida logo apos o prompt, por exemplo
  "/$ cat teste", e iniciar a resposta somente na linha seguinte. Viavel
  no Arduino como apresentacao/eco de entrada, sem reconhecer comandos.
  Tratar CRLF uma vez, UART cheio sem bloquear SPI, entrada rejeitada e
  eventual eco local para evitar duplicacao. Eco ocorre quando bytes chegam
  ao UNO; nao implica exibicao tecla a tecla em terminal que envia por linha.
- Editor mais claro: exibir arquivo em edicao, conteudo atual delimitado,
  instrucao de que linhas sao acrescentadas, salvar/cancelar/limpar e limite
  de64bytes. Eco e quebras podem ficar no Arduino; nome, conteudo, ocupacao e
  estado da edicao devem ser emitidos explicitamente pelo C-minus. UNO nao
  deve inferir modo/arquivo pelo texto de comandos nem executar a edicao.
  Proposta simples: cabecalho "Editando: teste", conteudo, instrucoes e
  prompt "teste >" fornecidos pela FPGA, com eco pelo UNO. Usuario pediu
  apenas registrar e continuar os testes, sem implementar nem regravar agora.

## Proximo passo

Usuario forneceu trace da shell fisica: banner, help, ls demo1, cat demoB e
ps0/4,1/4,2/2. Evidencia em reports/sistema-operacional/evidencias/
2026-11-02-shell-fisica-leitura.md. pwd nao esta comprovado nesse trecho.
Novo trace confirmou nano/salvamento, cat teste e cat copia com ola, ls com
demo1/teste4/copia4. Evidencia 2026-11-02-shell-fisica-edicao-copia.md na mesma
pasta; resultados informados pelo usuario. Usuario depois informou que os
testes de cancelamento, rename/remove passaram, sem nova transcricao.
Manter demo/teste; resultado esperado semcopia/copia2 nao foi retranscrito.
Coletar persistencia da shell por reinicio e
corte completo de alimentacao. Agente nao executou os ensaios fisicos.
Tarefa permaneceactive; nao prometer diretorios, loader, MMU, preempcao ou
isolamento de programas arbitrarios. Sem mudancas de firmware/ROM nesta etapa.
