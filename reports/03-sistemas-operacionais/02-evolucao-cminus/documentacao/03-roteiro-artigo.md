# Roteiro para um artigo completo sobre o microOS

Proposta de conteúdo em 2026-11-03. Este arquivo sugere o que explicar e
quais evidências reunir; não é o artigo final. O guia de uso é
[COMMANDS.md](../../../../operating_system/preempt/COMMANDS.md), e a visão geral
já escrita está em [01-visao-geral.md](01-visao-geral.md).

## 1. A pergunta que deve orientar o artigo

Como construir um microOS em C-minus, executado pelo processador original
implementado numa FPGA, com um Arduino como módulo de E/S e armazenamento,
mantendo o PC como terminal durante a operação?

A contribuição deve ser apresentada como integração de compilador, kernel,
mecanismos de hardware e periféricos. O leitor precisa conseguir seguir um
comando desde o teclado até a decisão do SO, a execução de instruções e a
resposta. Depois, o mesmo caminho pode ser aberto em detalhes por módulo.

## 2. Índice sugerido, na ordem de leitura

| Parte | Pergunta que o leitor deve conseguir responder | Conteúdo e ligação com o projeto |
|---|---|---|
|1. Motivação e objetivo|Qual problema educacional está sendo resolvido?|Aproveitar o compilador C-minus e a CPU FPGA para demonstrar processos, memória, arquivos e E/S reais|
|2. Requisitos e critérios de sucesso|O que exatamente conta como funcionar?|Responsabilidades FPGA/Arduino/PC, concorrência, preservação de contexto, bloqueio, persistência, tratamento de erros e limites|
|3. Arquitetura completa|Quem executa cada decisão?|Diagrama com terminal, módulo E/S, kernel/programas e armazenamento; separar política do SO de mecanismo do dispositivo|
|4. Plataforma e montagem|Em qual hardware o sistema pode ser reproduzido?|UNO R3, placa EP4CE10 fotografada, seleção explícita de perfil, conversão de nível, GND, alimentação, programação e reset; referenciar HARDWARE.md|
|5. Pipeline do compilador|Como um fonte vira instruções executáveis?|Flex/Bison, AST, semântica, IR, alocação de registradores, assembly, palavras de 32 bits e imagens; explicar o papel offline do Python|
|6. ISA e ABI|Qual contrato liga linguagem e processador?|Instruções, registradores, chamadas, stack frames, contexto, intrínsecos hw_* e diferenças entre modo legado e extensões opt-in|
|7. Organização do kernel|Quais decisões estão realmente em C-minus?|PCBs, estados, seleção de tarefas, serviços e tratamento de retornos; localizar kernel.cm/process.cm/shell.cm sem ainda virar listagem de código|
|8. Memória e contexto|Como uma tarefa para e volta sem perder seus valores?|Contexto35 palavras, PC/link/flags, pilhas, globais, slots, tradução e limites; separar organização de memória de isolamento completo|
|9. Escalonamento cooperativo e preemptivo|O que mudou ao acrescentar timer?|Yield/bloqueio/término no baseline, quantum de instruções no perfil novo, interrupção em fronteira segura e kernel não preemptado|
|10. Syscalls e bloqueio de E/S|Por que um input não pode parar todo o sistema?|TRAP, pedido pendente, retorno ao escalonador, espera por dispositivo, send PID VALOR e retomada do contexto correto|
|11. Programas e carregador|Como código armazenado no Arduino começa a executar na FPGA?|Catálogo PROGMEM, header, entrada, dados iniciais, checksum, chunks e cache compartilhado de instruções; arquivo de texto não é executável|
|12. Criação de processos e fork|O que um filho herda e o que se torna independente?|Criação por imagem versus cópia de contexto/dados, retorno diferente no pai/filho, PPID, slots e limites do que foi implementado|
|13. Protocolo de comunicação|Como uma palavra atravessa a conexão sem virar operação de outro PID?|Camada SPI com CRC/ACK/SEQ e camada de aplicação com operação/PID/token; retries, backpressure, filas e timeouts|
|14. Disco e sistema de arquivos|Onde estão os bytes e onde está o significado de arquivo?|EEPROM como dispositivo de blocos, redundância/CRC do armazenamento e metadados/nomes/handles no kernel; não confundir recuperação de bloco com transação completa de arquivo|
|15. Shell e experiência de uso|Como observar e controlar o sistema?|Os18 comandos, editor de linhas, estados por extenso, comando versus PID/token, entradas automáticas e limitações reais em relação a uma shell Linux|
|16. Validação e resultados|Como distinguir uma demonstração convincente de uma interpretação do log?|Compilador, programas canônicos, modelos, testes do sketch real, RTL, fit/timing e transcrições físicas, cada qual com seu alcance|
|17. Recursos e escolhas de engenharia|O que precisou mudar para caber e fechar timing?|Capacidade M9K, ROM/RAM/cache, literais compactos, deduplicação do catálogo, pilhas, pipeline e domínio de clock; apresentar números por versão|
|18. Evolução e rastreabilidade|Como chegamos à arquitetura atual?|Protótipo substituído, correção arquitetural, checkpoint cooperativo, preempção, catálogo20 e carga primeiro; ligar decisões ao inventário CSV|
|19. Limitações e trabalhos futuros|O que ainda falta provar ou implementar?|Ensaio da ordem nova, confirmação de todos os exits, poweroff, serialização do console, observabilidade, latência e restrições de proteção/recursos|
|20. Conclusão|Quais requisitos foram demonstrados e quais continuam abertos?|Retomar os critérios de sucesso usando apenas evidências identificadas, sem prometer compatibilidade POSIX ou execução segura de código arbitrário|

## 3. Os aprofundamentos mais úteis para ensinar o projeto

### Um comando atravessando o sistema

Escolher `cat demo` e acompanhar: linha do terminal, captura no UNO,
interpretação em C-minus, busca do nome, leitura de bloco, retorno dos dados
e apresentação. Depois repetir com `run auto`, cujo caminho inclui criação
de processos e carga de instruções. Esses dois casos explicam o conjunto
antes de apresentar todas as funções separadamente.

### Uma troca de contexto, com valores concretos

Mostrar dois processos com variáveis e pilhas diferentes. Registrar o PC,
alguns registradores e um valor local antes da interrupção e depois da
retomada. Um esquema antes/depois torna claro por que preservar apenas PC
não basta. Distinguir o estado que o hardware salva da política de seleção
que o kernel executa.

### Uma entrada bloqueada enquanto outro programa avança

Demonstrar `run all` com um processo esperando input e outro produzindo
resultado. Explicar por que a CPU não fica parada na instrução IN legada.
O estado mostrado como aguardando E/S atualmente não informa no texto se é
entrada ou saída; essa limitação de observabilidade também merece explicação.

### Carga começa primeiro e termina depois

Usar `run auto` em uma inicialização limpa com a imagem que cria carga primeiro.
O experimento remove o tempo de digitação como causa de espera. Observar
primeiro contexto executado, interrupções de quantum e exit, em vez de inferir
tudo pela ordem de OUTPUT. No replay do modelo registrado, PID 1 sofreu14
quantums e a ordem de exit foi2,3,4,5,6,7,9,10,8,1. Isso é resultado do modelo,
não uma medição nova de bancada. A ordem inicial ainda pode influenciar os
tempos; a conclusão é que não determina a mesma ordem de finalização.

### Pai e filho após fork

Usar um programa pequeno que modifique um global e um array local em cada
ramo. Exibir retornos, PPID e dados de ambas as cópias. Explicar que fork é
uma função sobre syscall neste projeto, enquanto run cria a partir de uma
imagem. Não apresentar o conjunto como implementação completa de fork/wait/exec
do Unix. Os dez programas canônicos não chamam fork automaticamente.

### Da palavra elétrica até a resposta correta

Separar os problemas: nível elétrico, amostragem/CDC, frame, confirmação,
pedido de serviço e retomada do processo. Explicar por que um token não é um
quantum e por que um CRC válido sozinho não garante que o serviço correto
foi realizado para o processo correto.

### Recuperação de armazenamento sem prometer mais do que ela cobre

Mostrar os bancos e a sequência de publicação de uma gravação de blocos.
Depois explicar a atualização de dados/metadados do filesystem, que pode
envolver mais de uma operação. Relacionar os testes de interrupção de escrita
ao nível em que realmente atuam. Uma leitura após reset não substitui o
ensaio de desligamento completo, e não se deve alegar atomicidade de uma
operação inteira de arquivo sem demonstrá-la.

### Por que certos ajustes do compilador foram necessários

Selecionar exemplos de operandos vivos, argumentos e preservação de dados
antes de um desvio/chamada, além de literais e endereços. Mostrar o C-minus,
o IR e poucas instruções geradas. Isso conecta um defeito visível no programa
à camada que precisava ser corrigida, em vez de atribuir todo erro ao kernel.

## 4. Figuras e tabelas que eu prepararia

| Material | O que deve mostrar |
|---|---|
|Diagrama de responsabilidades|PC, Arduino, CPU FPGA, kernel, catálogo e volume de arquivos|
|Pipeline de compilação|Fonte, IR, assembly, palavras, MIF/catálogo, programação e execução|
|Mapa de memória|Kernel, contextos, slots de usuário, pilhas e cache de código; unidades explícitas|
|Diagrama de estados|Livre, pronto, executando, bloqueado e encerrado, com os eventos de transição|
|Sequência de syscall|Usuário, mecanismo TRAP, kernel, UNO, resposta e retomada|
|Linha do tempo de CPU|Trechos de carga e outros processos, quantums e exits, com origem dos dados|
|Formato de comunicação|Frame SPI e pedido de aplicação em desenhos separados|
|Layout de armazenamento|Bancos físicos, blocos lógicos e metadados de arquivo|
|Tabela de versões|Checkpoint, capacidade, recursos, comandos disponíveis e evidência física associada|
|Matriz requisito/evidência|O que cada teste, simulação ou transcrição prova e o que não cobre|

Para uma figura destinada ao artigo, usar dados registrados e exportar um
artefato reproduzível. Uma linha do tempo ilustrativa deve ser rotulada como
ilustração; não apresentar valores inventados como medição do processador.

## 5. Plano de evidências para a seção de resultados

| Afirmação a investigar | Evidência necessária | Cuidado de interpretação |
|---|---|---|
|Os cálculos continuam corretos com troca de contexto|Valores canônicos porPID e exitcode0 no modelo/RTL, mais log da placa|Modelo e RTL podem concordar no mesmo erro se não houver oracle de resultado|
|Entrada bloqueada permite progresso de pares|Estado de input pendente e avanço de outra tarefa|Espera de teclado não prova preempção de programa CPU-bound|
|Carga executa primeiro, mas não encerra primeiro|Primeiro contexto, eventos de timer e syscalls/estados de término|OUTPUT final não equivale a exit; fixar a versão da ordem de PIDs|
|Uma falha de programa não encerra a shell|Caso inválido, código de falha e comando posterior respondido|Isso cobre limites implementados, não isolamento de qualquer binário arbitrário|
|Arquivos persistem|Conteúdo antes/depois de reset e de desligamento completo, em ensaios separados|Distinguir SRAM do modelo, EEPROM real e catálogo flash|
|A imagem cabe e tem timing interno válido|Relatórios Fitter/TimeQuest da imagem entregue|Folga de bits lógicos não equivale a M9K livre; exceções de SPI não qualificam o cabo|
|O experimento pode ser repetido|Fontes, configuração, hashes, entradas e roteiro de programação|Sem commits por iteração, reconhecer o alcance dos checkpoints e do worktree|

Resultados já executados estão em
[VALIDATION.md](../../../../operating_system/preempt/VALIDATION.md), e transcrições
de usuário em [evidencias/](../evidencias). Não executar nem declarar uma
nova bateria de ensaios só porque o artigo propõe essas perguntas.

## 6. Como tratar o histórico e a autoria das mudanças

Separar quatro coisas: requisito recebido, decisão tomada, alteração concreta
e evidência obtida. O protótipo inicial que deslocava decisões para hardware/PC
deve aparecer como uma tentativa corrigida; não rotulá-lo retroativamente como
o mesmo kernel C-minus. O primeiro checkpoint completo é o marco cooperativo;
o catálogo, preempção, fork e versões automáticas vieram depois.

Usar o [inventário CSV](02-inventario-codigo-so.csv) para localizar os trechos,
e seu [guia](02-inventario-codigo-so-LEIA-ME.md) para entender a origem. O CSV
é uma captura, não um histórico completo de todas as edições intermediárias.
HEAD difere do worktree por alterações anteriores ao SO também. Não inventar
datas ou atribuir todas as diferenças ao desenvolvimento desta disciplina.

## 7. Limites e próximos experimentos que merecem espaço

- A CPU é única; a concorrência alterna execução, sem dez núcleos paralelos.
- O kernel não é preemptado e a pilha de usuário é pequena. A proteção de
  slot não impede um programa de sobrescrever os próprios globais pela pilha.
- Há um cache de código compartilhado; troca de imagem pode acrescentar carga
  pelo SPI. Não tratar quantum de instruções como garantia de tempo real.
- Catálogo de vinte imagens não significa vinte processos simultâneos: há
  dez slots. Catálogo flash e arquivos EEPROM têm funções diferentes.
- O perfil atual ocupa toda a ROM de instruções e todos os 46 M9K. Expansões
  precisam de nova avaliação de código, memória e timing.
- A apresentação ainda permite OUTPUT entre chunks da shell. É uma limitação
  de console observada, que precisa ser separada de erro numérico da CPU.
- Os logs físicos devem ser associados à imagem correta. A versão antiga
  associa soma ao PID 1 e carga ao PID 10; a atual faz o contrário nos lotes.
- Latência real, estabilidade prolongada do SPI e persistência após poweroff
  precisam de evidência própria antes de serem apresentadas como comprovadas.

Uma conclusão adequada retoma quais critérios foram satisfeitos com qual
versão e quais experimentos continuam pendentes. Isso permite escrever um
artigo completo sem transformar propostas futuras em funcionalidades prontas.

## 8. Percurso curto para alguém conhecer o projeto

1. Ler a visão geral e entender a divisão PC/UNO/FPGA.
2. Usar help/progs/ps e acompanhar um comando de arquivo.
3. Executar os lotes e observar o bloqueio, os resultados e o término.
4. Abrir kernel, contexto, timer, loader e protocolo em diagramas separados.
5. Relacionar cada mecanismo ao compilador e ao hardware que o sustentam.
6. Fechar com testes, recursos, histórico e limites.

Esse percurso pode virar a ordem da apresentação didática. A estrutura do
artigo pode manter a metodologia antes dos resultados para facilitar revisão.
