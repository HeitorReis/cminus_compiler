# Validacao do perfil preemptivo — 2026-11-02

## Ordem atual dos lotes: carga primeiro (2026-11-03)

run all e run auto agora criam primeiro a imagem9/19 (carga/acarga), depois
as outras nove na ordem do catalogo. O catalogo/sketch nao mudou. Em boot
limpo PID1 e carga,PID2 soma,PID3 fat,PID4 fib,PID5 primo,PID6 maior,PID7 busca,
PID8 bubble,PID9 mdc,PID10 matriz. Atualizar somente o SOF para esta ordem.
O guia foi atualizado para os novos numeros send; exemplos abaixo desta
secao preservam a ordem historica anterior quando explicitamente indicados.

Kernel atual8192/8192,estaticos1489/1536. Os stubs legados task1/task2 exigidos
pelo hw_entry generico foram mantidos como return nao usados para caber a
criacao inicial de carga; somente task0 entra pelo kernel. Usuarios continuam
em imagens proprias, com exit porTRAP. Nenhuma mudanca em RTL sintetizavel.

WSL unittest discover preempt: **60 PASS**,74.165s. O teste do lote automatico
agora registra primeiro contexto de usuario e syscalls de exit, alem de
valores/estados. Replay das imagens finais no modelo mostrou:

- Primeiro usuario executado:PID1 carga.
- Ordem real de exit no modelo:2,3,4,5,6,7,9,10,8,1.
- PID1 sofreu14 interrupcoes de quantum; nao depende de input/yield.
- Imagens porPID:19,10,11,12,13,14,15,16,17,18.

Isto diferencia primeiro a executar, ultima saida e termino efetivo.
O resultado e do modelo, nao de nova transcricao fisica. O log anterior
interativo pertence a ordem antiga e nao muda retrospectivamente.

Quartus canonico:0erros/12avisos,3765LEs,46/46M9K,0virtualpins. Auditoria
clocks PASS;30 resumos de timing nao negativos,hold minimo0.165ns. NovoSOF
SHA256 `5c41cb15f8479a11f9b2bdb8d1db048eb8e7513a60989eabc086ce931a99e028`.
ROM MIF SHA256 `d59428cc3e59173c13f882cb0cb03307fcbb7e1bee4196b0c32a31f2f5f2d3d4`.
RAM MIF SHA256 `028b4c7b378eccc5b4366b559fd605b14824de3a1cfb5d1d3d69a3e2a4d5c18c`.
delivery_sha256.json foi atualizado; firmware/catalogo permanecem identicos.

RTL atual com as imagens finais: automatico PASS569bytes/2comandos em
425180330ns simulados; interativo PASS884bytes/9comandos em532369930ns.
Ambos compararam os valores canonicos de cada novo PID e exitcode0 de todos.
O primeiro/ultimo exit e os14 quantums citados acima foram observados no
modelo; nao se declara medicao de ordem de exit na placa a partir disso.

## Historico anterior: inclusao de versoes interativas e automaticas

O usuario forneceu o [primeiro log fisico interativo](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md):
todas as16 saidas numericas esperadas chegaram. O ps foi anterior as ultimas
saidas, portanto falta ps final com todos encerrados. Houve WARN SPI_BAD113
seguido de INFO SPI_RECOVERED. Foi observado OUTPUT intercalando chunks de
texto da shell; esse defeito de apresentacao permanece documentado.

A atualizacao seguinte inclui20 imagens:0..9 originais e10..19 automaticas,
com prefixo a. `run all` continua interativo; `run auto` inicia as dez extras.
As fontes automaticas usam atribuicoes C-minus, nao inputs simulados pelo
Arduino ou host. O limite continua dez usuarios simultaneos; a escolha e por
inicio e pode ser trocada sem reinicio ao liberar slots.

Kernel atual **8190/8192 instrucoes**,**1490/1536 estaticos**. suspend() passou
a salvar somente ctx0, pois so a shell privilegiada chama essa funcao;
usuarios entram pelo TRAP e seu contexto e salvo em ctx1 pelo hardware.
O ramo legado retirado abriu espaco para a selecao all/auto na ROM existente.
Nao houve alteracao da ISA, pinagem ou RTL sintetizavel nesta atualizacao.

Sem compartilhamento, o sketch de20 programas ocupava33160/32256 bytes e
foi recusado pelo compilador. Compartilhar arrays identicos somente leitura
no catalogo economizou5436 bytes, preservando as imagens logicas, indices,
headers e dados privados porPID na FPGA. Compile AVR real final:
**27724/32256 flash**,**1351/2048 SRAM**,697 bytes restantes.

Quartus canonico recompilado:0 erros/12 avisos,3765 LEs,46/46 M9K,0 pinos
virtuais. Auditoria de clocks PASS;30 resumos de timing nao negativos,
setup CLOCK_50+2.292ns/CPU+4.082ns e hold minimo+0.165ns. Mantem as mesmas
excecoes externas SPI: nao e qualificacao eletrica da bancada.

SOF atual no mesmo caminho canonico, SHA256
`d61e7abd85f923dc1d3cff391a4830c743e5788462a3b27a9157ca4a60707408`.
MIFs atuais:

- rom.mif: `f54525ea0b4177b24e956b317dce2f0c90371d430717aa705bbbb01e6a7cf35e`.
- ram.mif: `6604768875451c4cfbbe267473e40735fab9eeb605aa577b1cfd6e782f5e6e9b`.

`delivery_sha256.json` junto ao SOF registra60 hashes atuais de fontes,
catalogo,imagens e SOF. O congelamento preempt_fit_timing abaixo pertence
a primeira entrega; nao representa o kernel novo. As fontes originais nao
foram alteradas. Uma recompilacao pode mudar a ordem de spills no backend,
portanto nao se promete identidade binaria entre builds com hash Python
diferente; equivalencia funcional e verificada com as imagens compiladas.

Novos cenarios do kernel comprovam: run auto termina os dez sem syscall de
entrada; a mesma sessao depois inicia soma interativa e recebe send; versoes
individuais podem ser misturadas; lote sem slots falha sem matar a tarefa
existente; autox/allx nao sao confundidos com nomes reservados.
O harness do sketch verifica headers/dados/codigo dos20 e recusa indice20.
O runner RTL aceita `--auto` e dimensiona o catalogo completo.

Verificacoes finais executadas nesta atualizacao:

| Comando | Resultado |
|---|---|
| WSL `python3 -B -m unittest discover -s operating_system/preempt -q` | **60 PASS**,91.825s;inclui sketch real com arrays compartilhados |
| `python -B tools/run_preempt_kernel.py` | **PASS modelo/RTL**,884 bytes identicos,9 comandos,dez resultados |
| `python -B tools/run_preempt_kernel.py --auto` | **PASS modelo/RTL**,569 bytes identicos,2 comandos(run auto e ps),dez resultados sem send |
| Arduino CLI compile sketch preempt_os_io | PASS27724flash/1351SRAM |
| Quartus compile PreemptOS_EP4CE10 + auditoriaTimeQuest | PASS0erros/12avisos,30resumos de timing nao negativos |

Os60 testes incluem15 do catalogo/compilador; a maior pilha observada nas
vinte imagens continua14/32. As imagens/catalogo finais foram comparados
byte a byte com os usados nas duas simulacoes RTL. Os testes anteriores
de mecanismos RTL e perfil cooperativo ficam registrados no historico;
nao foram repetidos sem mudanca no RTL sintetizavel ou compilador
compartilhado nesta etapa.

Esta atualizacao automatica ainda nao foi programada/testada fisicamente pelo
agente ou usuario. O checkpoint parcial de fontes/imagem do primeiro lote
interativo foi verificado antes de editar; ele e separado do backup completo
cooperativo e nao captura EEPROM fisica.

Revisao isolada dos arquivos do integrador, feita pelo agente responsavel
pelo catalogo (sem revisar a propria entrega como independente), encontrou
duas lacunas de validacao. O runner agora exige resultados canonicos e
exitcode0 antes de gerar o esperado do RTL; o bench tambem verifica exitcode0.
O teste de rollback agora exige todos os novos slots FREE, preserva a tarefa
anterior e a retoma com resultado55; um header invalido no meio da preparacao
tambem deve liberar tudo. O agente confirmou os ajustes em leitura; a
integracao executa as verificacoes finais. Revisao nao cobriu toda a base.

Repeticao final apos os ajustes da revisao: `--auto` PASS569bytes/2linhas
em414167930ns simulados; interativo PASS884bytes/9linhas em521413530ns.
Ambos encerraram com0 erros e verificaram exitcode0 de todos os usuarios
no RTL, alem dos valores canonicos antes de gerar o esperado no modelo.

## Primeira entrega interativa: registro historico

Resultados executados pelo integrador no computador; **nenhum upload nem
ensaio nas placas foi realizado nesta entrega**. A prova fisica cooperativa
anterior nao valida automaticamente o perfil novo.

## Fontes e imagens

`kernel.cm` + `process.cm` + `shell.cm`, mensagens de `messages.json`,
compilados por `build.py`: **8186/8192 instrucoes**, **1486/1536 palavras
estaticas**, RAM fisica3072 palavras. Literais compactos somente no kernel.
`programs.py` compila as dez fontes canonicas em
`compiler/docs/input/cminus/01_...txt` ate `10_...txt` para o catalogo nativo.
`catalog.h` e `manifest.json` sao produtos dessa compilacao, nao fontes editaveis.

SOF final do projeto canonico:
`processor/Processor_home_testing/preempt_os_ep4ce10_output/PreemptOS_EP4CE10.sof`.
358762 bytes; SHA256
`e7f99c26f112c97adb667b2cb771eb1bb64bde97030207922ee436d5fde654a0`.
Esse hash identifica a compilacao registrada; uma recompilacao pode altera-lo.

MIFs desta entrega:

- rom.mif: `ff85c11f14df27266c614d1ecec90a4277a31898cf6fd4b4a88cca7a9a3ce899`.
- ram.mif: `8120b9d5df492a0cd32209bc7d12c7784fa02851b62e48f739de9fd6a2e95b89`.

O congelamento `processor/Processor_home_testing/preempt_fit_timing/` contem
fontes/MIFs e `source_sha256.json`. Conferidos24 hashes de fontes/SDC/MIF
contra o worktree final: iguais. QSF/QPF congelados usam caminhos diferentes
por construcao; a compilacao canonica foi executada separadamente com as
mesmas fontes/MIFs e teve os mesmos recursos e slacks.

Conferencia adicional contra o ZIP: kernel.cm, shell.cm, demo.cm,
scheduler.cm do perfil anterior e software_os_io.ino estao byte a byte
preservados. Apenas o teste antigo `target/test_build.py` foi ajustado para
reconhecer o conjunto ampliado de intrinsecos do compilador compartilhado.

## Verificacoes executadas

| Comando, a partir da raiz | Resultado real |
|---|---|
| WSL: `python3 -B -m unittest discover -s operating_system/preempt -q` | **52 PASS**,41.974s; sete cenarios integrados de kernel, mais compilador/catalogo/sketch real |
| WSL: `python3 -B -m unittest discover -s operating_system/target -q` | **71 PASS**,24.867s; regressao do perfil anterior e intrinsecos |
| WSL: `python3 -B compiler/codegen/assembler_regressions.py` | PASS |
| WSL: `make -C compiler test_analysis` | PASS validos/lexico/sintaxe/semantica; artefato VPP opcional ausente foi SKIP |
| Python Windows: `python -B tools/run_preempt_os_rtl.py` | **45 cenarios de CPU PASS**,55 verificacoes de controle PASS, wrapper SPI/reset PASS |
| Python Windows: `python -B tools/run_preempt_kernel.py` | **PASS modelo/RTL**,884 bytes textuais identicos,9 linhas, resultados dos10 PIDs identicos |
| Python Windows: `python -B tools/run_software_os_kernel.py` | PASS perfil cooperativo no RTL compartilhado,2 boots,118 transferencias,4 leituras/5 gravacoes |
| Arduino CLI: compile `--fqbn arduino:avr:uno` do sketch novo | **20820/32256 bytes flash**,**1351/2048 SRAM**,697 bytes livres para pilha/locais |
| Quartus20.1.1: `quartus_sh --flow compile PreemptOS_EP4CE10` | **0 erros,12 avisos**,fitEP4CE10 e timing interno PASS |
| TimeQuest: report_clocks, report_sdc -ignored, check_timing, report_ucp | PASS CPU/CLOCK_50 explicitos,sem registrador sem clock,sem endpoints nao restritos na auditoria |

O Arduino CLI usado foi `operating_system/build/toolchain/cli/arduino-cli.exe`,
com `--config-file operating_system/build/toolchain/arduino-cli.yaml`,
`--build-path` em pasta temporaria e fonte
`operating_system/io_module/preempt_os_io`. O comando fez **compile**, nao upload.

## O que os testes demonstram

- Kernel compilado inicia10 processos, conserva contexto e entrega os valores
  documentados no [roteiro](README.md). Ha eventos de timer sem yield das
  fontes. PID bloqueado em entrada nao impede outro de produzir resultado.
- Loader busca header/dados/codigo pelo periferico bruto. Header com tamanho
  negativo e checksum de codigo incorreto sao recusados antes de executar.
- `fork()` retorna2 no paiPID1 e0 no filhoPID2 no caso especifico; dados
  globais e array local divergem sem modificar a copia do outro processo.
  Estado final preserva PPID1 no filho. Esse caso foi executado no modelo;
  a copia de contexto/mapeamento tem testes RTL dos mecanismos, sem alegar
  que esse programa de fork foi ensaiado fisicamente.
- Shell edita, copia, cancela, renomeia, remove e le apos reiniciar o modelo
  conservando os blocos. Arquivos tambem funcionam enquanto `carga` avanca.
- Verificacoes de SP nos testes do kernel e medicao dos10 programas:
  soma11,fat11,fib13,primo13,maior10,busca11,bubble12,mdc12,matriz13,carga14
  palavras de pilha, limite32. Isso cobre os caminhos executados, nao prova
  limites para entradas/programas arbitrarios.
- Acesso de usuario a dispositivo privilegiado e escrita no endereco0 causam
  falha -14 e a shell continua utilizavel. Bancada RTL cobre limites de PC,
  slots1..10, contexto35 palavras, flags, DIV, timer, syscall e LIT negado
  ao usuario. Condicoes falsas nao devem causar syscall/falha espuria.
- O teste de firmware compila e executa o sketch C++ real com doubles de
  SPI/UART/EEPROM, exercitando payloads32bits, eco, filas e erros. Nao e
  substituto da medicao do cabo nem da pilha em hardware AVR.

## Fit, temporizacao e limites da evidencia

Fit final: **3765/10320 LEs**,376832/423936 bits logicos de memoria,
**46/46 M9K**,0 pinos virtuais. Os bits fisicos de implementacao de RAM
ocupam423936/423936; os89% logicos nao representam11% de M9K livre.

TimeQuest examinou30 resumos nas tres condicoes de modelo. Todos os slacks
nao negativos: setup CLOCK_50 pior2.292ns,CPU4.082ns; hold minimo global
0.165ns. Nenhum relaxamento adicional do SDC foi feito para obter esses valores.
Os caminhos externos SPI continuam nas excecoes do SDC anterior: sao
**temporizacao interna**, nao qualificacao eletrica do SPI/cabos/divisores.

Os12 avisos incluem entradas de escrita nao utilizadas da ROM inferida,
logica removida/saidas constantes, LogicLock sem licenca e atribuicoes de I/O
incompletas (drive strength nao explicitado nas saidas)/requisitos eletricos3,3V.
Nao foram tratados como prova de defeito
funcional nem como certificacao eletrica. Conferir VCCIO/conversores na bancada.
ModelSim tambem emite um aviso legado sobre `unsigned` em Verilog2001 ao
compilar PC_main; simulacao final terminou sem erros.

Uma tentativa anterior `preempt_fit_verified/` tinha setup e hold negativos;
nao e a imagem entregue. Registro de instrucao no CLOCK_50 e confirmacao do
PC nesse mesmo dominio resolveram os caminhos. O full RTL foi repetido
depois dessas mudancas e comparou os884 bytes com sucesso.

## Revisao e pendencias

Houve revisao do integrador, com conferencias de contrato, buffers, privilegios,
fairness do carregador e particoes de memoria. Os dois agentes entregaram
seus componentes; nao houve parecer final de revisor independente porque
as sessoes dos agentes terminaram por limite do servico. Nao se declara
revisao independente concluida.

Pendencias concretas: carregar o **par novo** nas placas; registrar progs,
run all, entradas porPID, saidas e ps final; confirmar erros/recuperacao SPI
sem perda de operacoes; testar persistencia apos desligamento completo;
medir estabilidade/latencia e margem eletrica na montagem real. Nenhuma
destas pendencias foi marcada como PASS pela simulacao.
