# Equipe de agentes para o microOS cooperativo

> Plano inicial de 2026-10-13, mantido para rastreabilidade. Interfaces ditas
> atuais abaixo descrevem o baseline da epoca, nao a montagem de hoje. Desde
> a correcao, kernel/escalonamento/filesystem ficam em C-minus na FPGA;
> UNO e modulo E/S/EEPROM; PC e somente terminal. Guias revisados em 2026-10-16:
> [uso](../../../operating_system/target/USAGE.md) e
> [montagem fio a fio](../../../operating_system/target/HARDWARE.md).
> SPI fisico ainda depende do mapa dos headers, mesmo apos a foto OMDAZZ.

Execucao iniciada em 2026-10-13, com agentes de contextos independentes e
conjuntos exclusivos de arquivos na workspace compartilhada. O coordenador
integra as entregas e resolve mudancas que atravessam os contratos.
Objetivo: tarefas cooperativas, console pelo Arduino, disco simulado, arquivos,
memoria e registradores inspecionaveis, com programas dentro dos limites
documentados. A montagem faz parte da entrega. O
[guia de hardware](guia-hardware.md) existente e um rascunho preliminar;
por orientacao do usuario, sua versao final sera entregue ao encerrar a
implementacao e a validacao, refletindo a interface efetivamente desenvolvida.

## Hardware informado e perfis do repositorio

O usuario confirmou Arduino UNO R3 basico. Conversores, armazenamento,
instrumentos e revisao fisica da FPGA ainda nao foram informados.

| Perfil | Projeto Quartus | Dispositivo configurado | Interface atual |
|---|---|---|---|
| Domestico RZ301 | `processor/Processor_home_testing/` | Cyclone IV E EP4CE6E22C8 | KEY[2:0] = valor; KEY[3] = submit; RESET_N = reset |
| Universitario DE2-115 | `processor/Processor/` | Cyclone IV E EP4CE115F29C7 | SW[7:0] = valor; SW[15] = submit; SW[16] = reset; SW[17] = bloqueio de clock |

Dispositivos e interfaces foram conferidos nos respectivos QSFs e wrappers.
A selecao do perfil depende da placa real: chamar ambos de Cyclone IV nao
torna pinagem, recursos, controles nem SOF intercambiaveis. O firmware Arduino
atual esta associado ao perfil domestico. O agente FPGA deve identificar o
perfil de destino antes de compilar ou atribuir novos GPIOs; manter a logica
comum e a adaptacao de placa separadas conforme os contratos existentes.

O UNO R3 usa GPIO de 5 V, enquanto a interface home esta configurada em 3,3 V.
Prever conversao de nivel no contrato eletrico, inclusive no enlace futuro.
Nao fechar posicoes de jumpers a partir de numeros de pinos do encapsulamento.

## Papeis e limites de escrita

Os caminhos abaixo sao areas de responsabilidade, nao autorizacao para alterar
todos os seus arquivos. O orquestrador define a lista concreta por rodada.

| Agente | Missao | Area principal | Aceite |
|---|---|---|---|
| 1. Orquestrador/arquitetura | Fixar contratos, dependencias e marcos; integrar | Planejamento e contratos compartilhados | Interfaces versionadas, demo integrada |
| 2. Baseline/limpeza | Inventariar estado, reproduzir falhas, propor remocoes | Inventario e scripts de baseline | Evidencia por falha; lista de remocoes justificada |
| 3. Compilador/ABI/ISA | Definir chamadas, yield, retorno e contexto | `compiler/` e contrato ABI | Fonte -> binario correto; concordancia com simulador/RTL |
| 4. Memoria/registradores | Definir mapa, pilhas e limites; corrigir armazenamento | Modulos de RAM/banco de registradores | Larguras uniformes, limites e pilhas sem sobreposicao |
| 5. Kernel/escalonador | PCBs, fila de prontos, yield, bloqueio e termino | Area de kernel a definir em `operating_system/` | Duas tarefas alternam e preservam contexto |
| 6. Arduino/console | Entrada, saida, transporte, timeouts e ponte de perifericos | `operating_system/io_module/` | Respostas completas, sem perda silenciosa, modelo suportado |
| 7. Disco/MicroFS | Backend de blocos e sistema de arquivos | Area de storage/MicroFS a definir | Criar, ler, escrever, remover e remontar sem corromper |
| 8. Simulador/verificacao | Modelar os contratos e executar cenarios reproduziveis | `tools/`, fixtures e regressao | Resultados esperados e falhas de limite reproduziveis |
| 9. FPGA/montagem | Transporte RTL, CDC, GPIO, Quartus e guia fisico | `processor/Processor_home_testing/` | Fit/timing, conector real identificado, ensaio em placa |
| 10. Revisao/integracao | Revisar entregas com contexto independente; validar demo | Revisao e roteiro integrado | Evidencia cruzada, sem confundir simulacao com placa |

Evitar concorrencia nos mesmos arquivos: agente 4 e agente 9 dividem os modulos
RTL por lista; agente 6 e agente 7 dividem firmware de transporte e backend de
blocos por lista. Se a separacao exigir uma interface nova, fechar o contrato
antes de editar. Somente o integrador consolida as mudancas compartilhadas.

## Contexto separado e entrega de cada agente

Cada agente recebe uma tarefa limitada, os contratos aprovados, os arquivos
necessarios, uma lista de arquivos que pode editar e um criterio de aceite.
Usar branches/worktrees isolados quando a implementacao comecar. A referencia
inicial deve ser a mesma revisao integrada, incluindo as mudancas locais que
forem necessarias; worktrees novos nao copiam automaticamente mudancas pendentes.

Cada entrega deve conter diff, comandos realmente executados, resultados,
limites conhecidos e impacto nos contratos. Uma explicacao de outro agente
nao substitui leitura do produtor e consumidor da interface. O revisor recebe
contratos, diff e criterios de aceite em contexto proprio.

## Rodadas e dependencias

1. **Baseline e bancada:** inventariar mudancas existentes, identificar placas,
   ferramentas e componentes; testar Arduino e FPGA separadamente; preparar eco
   IN/OUT; registrar conectores reais no contrato de hardware. Limpeza produz
   proposta revisavel. A redacao final do guia fica para a ultima rodada.
2. **Contratos:** fechar mapa RAM/ROM, unidade de endereco, ABI/contexto, limites,
   estados de processo e transporte Arduino-FPGA. Definir quem possui cada arquivo.
3. **Base de execucao:** corrigir memoria e ABI; implementar modelo equivalente
   no simulador; conferir RTL e fit. Kernel avanca com interfaces estaveis.
4. **Escalonamento e transporte:** kernel implementa yield/bloqueio/termino;
   Arduino e FPGA implementam console bidirecional em paralelo sobre o mesmo
   contrato de quadros. Testar cada lado antes de integrar na placa.
5. **Disco e arquivos:** validar backend de blocos, depois MicroFS e persistencia;
   integrar bloqueio de I/O sem paralisar todas as tarefas.
6. **Shell e demonstracao:** unir execucao, lista de processos, arquivos e
   inspecao controlada de memoria/registradores; reproduzir a demo no perfil
   FPGA selecionado. Consolidar o guia fisico final depois desses resultados.

Com escalonamento cooperativo, um programa que nunca cede o processador pode
monopolizar a CPU. `IN` bruto tambem pode paralisar o processador inteiro:
as chamadas do kernel devem bloquear a tarefa e permitir executar outra.
Sem protecao de memoria/traps, nao prometer isolamento de codigo arbitrario;
definir programas suportados, limites e recuperacao por reset quando necessario.

## Guia fisico como criterio de aceite

O agente FPGA deve entregar uma tabela `sinal -> pino FPGA -> conector/terminal`,
baseada no esquema da revisao real. O agente Arduino confere sentido e niveis.
O revisor verifica conflitos com chaves, fontes, habilitacao dos conversores e
MISO compartilhado. Durante o desenvolvimento, manter o contrato de hardware
com os dados necessarios a montagem. Ao encerrar, consolidar o guia com
componentes usados, desenhos e fotos anotadas da montagem real quando disponiveis,
alem da sequencia de carga/reset/teste. Etapas fisicas ainda nao ensaiadas devem
permanecer explicitamente pendentes na entrega.

Acoes manuais ficam explicitas: conectar fios, medir tensoes e acionar reset
exigem alguem na bancada. Agentes podem preparar arquivos e analisar evidencias;
nao podem atestar uma montagem que ninguem ensaiou.

## Limpeza e encerramento

Remover somente itens comprovadamente dispensaveis para o escopo escolhido,
depois de revisar referencias e executar a verificacao correspondente.
Nao descartar mudancas locais do usuario, evidencias historicas, fontes de
geradores nem o projeto universitario apenas porque a entrega usa a RZ301.
Nao acessar `reference/` durante a exploracao normal.

Encerrar com uma demonstracao: duas tarefas cedem a CPU, uma tarefa bloqueia
aguardando I/O enquanto outra avanca, a entrada/saida passa pelo Arduino,
um arquivo persiste apos remontagem, os limites de memoria sao exercitados
e a mesma carga tem resultados comparados entre simulador, RTL e placa.
Preempcao, memoria virtual e isolamento forte ficam fora desta primeira entrega.
