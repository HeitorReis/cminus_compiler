# Debriefing, parte 1: objetivo, decisões e evolução geral

Data: 2026-11-03. Esta primeira parte explica o raciocínio do projeto.
O detalhamento de funções, arquivos, instruções e diffs fica para a próxima
etapa, quando o usuário pedir. Nenhum commit ou push faz parte desta entrega.

## O objetivo que organiza todo o projeto

Construir um pequeno sistema operacional que rode de verdade no processador
implementado na FPGA, escrito em C-minus e compilado pelo compilador existente.
O usuário conversa com esse sistema por um terminal no PC. O Arduino fornece
os periféricos que a FPGA precisa para conversar e armazenar dados.

```mermaid
flowchart LR
    U[Usuário] <--> PC[PC: teclado e tela do terminal]
    PC <-->|USB serial| A[Arduino UNO: módulo de E/S]
    A <-->|SPI: pedidos e respostas| F[FPGA: processador original executa SO e programas em C-minus]
    A <--> D[EEPROM: blocos persistentes dos arquivos]
    C[Flash: catálogo de programas compilados] --> A
```

O PC apresenta a conversa. O Arduino realiza operações de dispositivo. O SO
na FPGA interpreta o pedido, escolhe processos e decide o significado dos
dados. Por exemplo, em `cat demo`, o Arduino pode ler bytes da EEPROM, mas
é o código C-minus que procura o arquivo chamado demo e decide o que mostrar.

A [versão em raias por responsabilidade](figuras/README.md) detalha essa
separação em PNG/SVG e fonte Mermaid, incluindo os mecanismos RTL da FPGA.

## Decisões que orientaram a versão corrigida

| Decisão | Motivo | Resultado esperado |
|---|---|---|
| SO em C-minus na FPGA | Atender ao objetivo da disciplina | A política do SO é código executado pelo processador do projeto |
| Preservar o processador original | Aproveitar e demonstrar o trabalho de compilador e arquitetura | Extensões fornecem mecanismos; o kernel continua decidindo |
| Arduino como E/S | Fornecer terminal e armazenamento com os componentes disponíveis | Operações externas não exigem transferir o SO para o PC |
| PC somente como terminal durante a operação | Demonstrar autonomia do conjunto FPGA/Arduino | Não depender de um serviço de arquivos ou escalonador no computador |
| Começar cooperativo | Validar contexto, memória e bloqueio antes de interrupções automáticas | Uma base verificável antes de aumentar a complexidade |
| Usar contratos e testes cruzados | Localizar erros de compilador, software, RTL e comunicação | Saber o que foi realmente validado em cada camada |

Essas decisões não surgiram todas antes do primeiro protótipo. Houve uma
correção importante de rumo: a primeira implementação deslocava decisões
para um núcleo de hardware e serviços no PC. Isso não atendia ao requisito
que o usuário esclareceu. A versão válida foi refeita com kernel em C-minus
na CPU original. Esse desvio faz parte do histórico, não da arquitetura final.

## Preparar o sistema e executar o sistema são momentos diferentes

```mermaid
flowchart TB
    subgraph PREP[Preparação no PC]
        S[Fontes C-minus] --> COMP[Compilador: análise, código e assembly]
        COMP --> K[Imagem do kernel para a FPGA]
        COMP --> P[Imagens dos programas para a flash do Arduino]
        R[Fontes RTL do processador e mecanismos] --> Q[Quartus]
        K --> Q
        Q --> SOF[SOF para configurar a FPGA]
    end
    subgraph RUN[Operação depois da programação]
        SOF --> F[FPGA executa as instruções]
        P --> A[Arduino entrega instruções e E/S quando solicitado]
        A <--> F
        T[PC funciona como terminal] <--> A
    end
```

Partes do compilador e dos testes são escritas em Python. Isso não faz o SO
ser Python: essas ferramentas preparam ou verificam as instruções. Na bancada,
quem executa kernel e programas é a CPU da FPGA. Os modelos de teste não
devem ser confundidos com o sistema em funcionamento nas placas.

## O que existia no primeiro checkpoint completo

O marco é `2026-11-02_205147_shell-cooperativa-validada`, salvo antes de
começar a mudança para dez programas e preempção. Já existiam:

- Kernel C-minus e troca de contexto no processador original.
- Escalonamento cooperativo: yield, bloqueio e término devolviam a CPU.
- Espera de entrada sem bloquear o progresso das outras tarefas.
- Shell textual e operações simples de arquivos em C-minus.
- Arduino como console e dispositivo de blocos em EEPROM.
- Montagem SPI, conversão de tensão, diagnóstico e ensaios físicos registrados.

As tarefas eram funções conhecidas na imagem compilada com o kernel. Ainda
não era o catálogo de vinte imagens com carregamento dinâmico. A apresentação
legível de PID/pai e os ajustes posteriores de eco/editor também pertencem
à fase seguinte. O checkpoint salva arquivos e ferramentas, não o conteúdo
vivo da EEPROM ou o estado instantâneo da FPGA.

## O que mudou depois do checkpoint

```mermaid
flowchart LR
    subgraph ANTES[Antes: cooperativo]
        K1[Kernel escolhe uma tarefa] --> P1[Tarefa executa]
        P1 -->|yield, bloqueio ou término| K1
    end
    subgraph DEPOIS[Depois: preemptivo]
        K2[Kernel escolhe um processo] --> P2[Processo executa]
        P2 -->|syscall, bloqueio ou término| K2
        P2 -->|quantum esgotado| HW[Hardware salva contexto e retorna ao kernel]
        HW --> K2
    end
```

O centro da decisão permaneceu em C-minus. A mudança foi acrescentar um
caminho para o kernel recuperar o processador mesmo que o programa não
chame yield. É concorrência numa CPU única: um programa executa por vez,
com alternância e preservação do ponto onde cada um parou.

| Desenvolvimento posterior | Problema que resolveu |
|---|---|
| Catálogo e carregador | Permitir escolher programas compilados, em vez de só tarefas fixas da ROM do kernel |
| Contexto e memória por processo | Retomar cada programa com seus próprios valores, pilha e ponto de execução |
| Timer e entrada no kernel | Recuperar a CPU de um programa que continua calculando sem cooperar |
| Syscalls e identificação de PID | Pedir serviços ao SO e associar respostas ao processo correto |
| fork | Criar um processo a partir do contexto e dos dados de outro, quando houver slot |
| Versões automáticas | Repetir os cálculos sem depender do tempo de digitação do usuário |
| Melhorias de console | Distinguir sucesso de comando, estado de processo e arquivo em edição |

O catálogo fica na flash do Arduino, e os dados e contextos ativos ficam
na FPGA. Arquivos persistentes ficam em outro armazenamento lógico, apoiado
na EEPROM. Portanto criar um arquivo de texto não o transforma automaticamente
em programa executável. A FPGA solicita a carga da imagem compilada apropriada.

## Por que colocar carga primeiro

A nova ordem dos dois lotes começa por carga/acarga, que recebe PID1 em
boot limpo. Isso não dá prioridade permanente: o kernel continua alternando
as tarefas pelo mesmo escalonador. O catálogo mostrado por progs não precisa
ter a mesma ordem da fila de processos.

O objetivo da demonstração é ver outro processo terminar enquanto o primeiro
ainda tem trabalho. O modo automático evita confundir esse efeito com espera
por teclado. Para atribuir o resultado à preempção, os testes também observam
o primeiro contexto executado, interrupções de quantum e chamadas de término;
uma linha OUTPUT não equivale a um exit. Na placa, a nova ordem ainda exige
carregar o SOF atualizado e registrar o ensaio.

Na execução observada do modelo, PID1 iniciou primeiro, sofreu14 interrupções
de quantum e terminou por último. A ordem de exit foi2,3,4,5,6,7,9,10,8,1.
Os dois lotes também passaram na comparação com RTL, verificando valores e
terminação sem erro. Essa observação do modelo não é um log novo de bancada.

## Limites do que já foi observado

O primeiro log físico do lote interativo contém todas as saídas esperadas,
mas o ps veio antes das últimas saídas: falta a confirmação final de todos
encerrados. A versão automática e a nova ordem têm validações de software/RTL
registradas separadamente dos ensaios nas placas. Ainda há mistura de texto
de OUTPUT com chunks da shell, e falta comprovar persistência após desligamento
completo. O debriefing não transforma essas pendências em resultados aprovados.

## Rastreabilidade para a próxima parte

- [Registro funcional de alterações](../relatorio-correcao-arquitetura.md).
- [Guia do perfil preemptivo](../../../../operating_system/preempt/README.md).
- [Validação, imagens e limites](../../../../operating_system/preempt/VALIDATION.md).
- [Primeira evidência física do lote](../evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md).

Na próxima etapa, cada tema poderá ser aberto como: requisito, comportamento
antigo, mudança de código, comportamento novo, teste e limite conhecido.
Esta primeira parte não antecipa a revisão detalhada arquivo por arquivo.
