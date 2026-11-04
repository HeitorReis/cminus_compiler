# Roteiro de apresentação — PC2 e PC3

24 slides × 50 segundos = 20 minutos. Os tempos incluem explicação dos diagramas e pausas. Ensaie em voz alta: a duração real depende do ritmo. Não há avanço automático; o cronômetro é manual.

Abra o HTML no navegador. Setas ou PageUp/PageDown navegam; Enter alterna tela cheia; H mostra controles; T inicia/pausa cronômetro; L ativa laser; F ativa foco; R reinicia. O HTML não contém roteiro de fala. Este documento é independente; o apêndice técnico pode ser aberto por A ou pelos termos clicáveis.

As animações são explicações esquemáticas, não capturas de simulação nem novas evidências. Os resultados citados são históricos documentados.

O prompt foi adaptado da arquitetura de sete agentes recuperada do chat “Criar apresentação Heitor Reis”, de 26/10/2026. A conversa “Resgate de Prompt HTML” identificava o modelo como uma reconstrução do AeroTech Deck Architect. Não é uma recuperação literal do primeiro prompt.

## 01 · 00:00–00:50 · microOS

O objetivo do projeto é executar um sistema operacional pequeno sobre o processador que desenvolvemos, usando o nosso compilador C-minus. Nesta apresentação vou conectar o planejamento do PC2 ao desenvolvimento do PC3: primeiro as decisões, depois os mecanismos e, finalmente, as evidências. O sistema é didático, mas o núcleo executa instruções na FPGA. O Arduino fornece os dispositivos e o computador funciona como terminal durante a operação. A pergunta central é como uma CPU inicialmente dedicada a um programa passou a alternar processos e oferecer arquivos e uma shell.

0–15 s: objetivo. 15–35 s: situar PC2 e PC3. 35–50 s: apontar os três componentes.

Fonte: PDF PC2, introdução; README.md

## 02 · 00:50–01:40 · A plataforma inicial

O ponto de partida já tinha processador de 32 bits, banco de registradores, memórias e instruções de entrada e saída. Isso permitia executar um programa, mas ainda não fornecia os mecanismos necessários para um sistema operacional preemptivo. No PC2, a memória de dados tinha apenas 64 posições e o planejamento previa ampliá-la depois de medir o uso. Também faltavam temporizador e um caminho completo de interrupção. A decisão foi preservar o processador e acrescentar os mecanismos necessários, em vez de transferir as decisões do sistema operacional para outro computador.

0–20 s: recursos existentes. 20–40 s: limitações. 40–50 s: decisão de preservar a CPU.

Fonte: PDF PC2, seções 1, 2 e 3.2

## 03 · 01:40–02:30 · PC2: a proposta

O PC2 definiu quatro gerenciamentos. Processos precisariam de estados, PCB e round-robin. Memória seria organizada em partições fixas, compatíveis com a escala do projeto. Arquivos teriam operações de criação, leitura, escrita, renomeação e remoção. Entrada e saída seriam modularizadas por drivers. O núcleo monolítico foi escolhido por concentrar os serviços num sistema pequeno e facilitar a integração. Essas quatro áreas explicam o restante da apresentação: cada mecanismo de hardware existe para permitir que o código C-minus implemente uma dessas políticas.

0–10 s: núcleo monolítico. 10–40 s: quatro gerenciamentos. 40–50 s: ligar ao hardware.

Fonte: PDF PC2, seções 2 e 3

## 04 · 02:30–03:20 · Evolução

O desenvolvimento passou por uma base cooperativa antes da preempção. Primeiro validamos o contexto, a shell, os arquivos e o bloqueio de entrada e saída. Nesse estágio a CPU voltava ao núcleo quando uma tarefa cedia, bloqueava ou terminava. Depois acrescentamos o temporizador para recuperar a CPU mesmo quando o programa continuava calculando. Houve também uma correção arquitetural: decisões inicialmente deslocadas para hardware e serviços no PC foram trazidas para o núcleo C-minus na CPU original. O perfil cooperativo foi preservado como marco de comparação.

0–15 s: planejamento. 15–30 s: cooperativo. 30–50 s: correção de rumo e preempção.

Fonte: documentacao/01-visao-geral.md

## 05 · 03:20–04:10 · Responsabilidades

Durante a preparação, o computador compila fontes e programa as placas. Durante a execução, ele apresenta o terminal. O Arduino recebe texto, transmite pedidos e respostas e acessa os meios de armazenamento. É a FPGA que executa o kernel, a shell, o carregador e o escalonador em C-minus. Num cat demo, por exemplo, o Arduino lê blocos, mas o sistema operacional na FPGA interpreta o nome e organiza o arquivo. Essa separação é essencial para demonstrar que o SO está no processador do projeto e não escondido no computador.

0–15 s: PC. 15–30 s: UNO. 30–50 s: FPGA e exemplo cat.

Fonte: README.md; operating_system/preempt/README.md

## 06 · 04:10–05:00 · Compilação

A preparação começa nas fontes C-minus. O front-end em C com Flex e Bison reconhece o programa, constrói sua representação e verifica a semântica. O back-end em Python transforma a representação intermediária em assembly e o assembler codifica instruções. Essas ferramentas executam fora da FPGA. O resultado é uma imagem que a CPU consegue executar. Precisamos manter coerentes os contratos entre compilador, imagens, simulador e RTL. Python aparece na construção e nos testes; isso não transforma o kernel em um sistema Python durante a execução nas placas.

0–15 s: front-end. 15–35 s: back-end e assembler. 35–50 s: preparação versus execução.

Fonte: compiler/README.md; documentacao/01-visao-geral.md

## 07 · 05:00–05:50 · Imagens do sistema

A saída da compilação toma dois caminhos. A imagem do kernel inicializa a ROM usada no projeto da FPGA. As imagens dos programas compõem o catálogo na flash do Arduino. O Quartus integra o RTL e as memórias e produz o SOF que configura a FPGA. Depois disso, a shell pode escolher uma imagem do catálogo para execução. Alterar kernel ou hardware exige reconstruir a configuração correspondente; alterar programas exige atualizar o catálogo. Os dois componentes precisam pertencer à mesma revisão do protocolo para que a integração funcione.

0–20 s: dois destinos das imagens. 20–35 s: Quartus. 35–50 s: compatibilidade da revisão.

Fonte: operating_system/preempt/README.md

## 08 · 05:50–06:40 · BIOS e partida

Aqui existe uma diferença importante entre proposta e implementação. O PC2 descreveu uma BIOS capaz de localizar o microOS no armazenamento, carregá-lo e iniciar a execução. Na versão atual, o kernel já está na ROM da FPGA e a partida entra nessa imagem. O carregador posterior busca programas do usuário, não o próprio kernel. Portanto, não apresento isso como a BIOS completa originalmente descrita. Está registrada uma pergunta ao professor sobre a aceitação dessa organização ou a necessidade de uma etapa adicional de boot a partir do armazenamento.

0–20 s: BIOS prevista. 20–35 s: partida atual. 35–50 s: diferença de requisito.

Fonte: PDF PC2, 4.1; .agents/tasks/03-microos-preemptivo.md

## 09 · 06:40–07:30 · Armazenamento

O HD emulado foi concretizado com armazenamento acessado pelo Arduino. A organização atual separa a flash, que contém um catálogo somente de leitura de programas compilados, da EEPROM, que guarda arquivos. A política do sistema de arquivos continua no C-minus: nomes, tamanhos e operações são decisões do SO. O firmware fornece operações de dispositivo. No PC2 os programas e arquivos eram previstos no mesmo MicroFS. Essa unificação não foi implementada na versão atual. Criar um texto na shell não gera um executável, e o Arduino não compila C-minus.

0–20 s: flash e EEPROM. 20–35 s: política versus dispositivo. 35–50 s: diferença para PC2.

Fonte: PDF PC2, 3.3; operating_system/preempt/README.md

## 10 · 07:30–08:20 · Comunicação

O usuário digita no terminal, o texto chega ao Arduino por USB serial e segue pelo enlace SPI até a FPGA. O caminho inverso transporta as respostas. O UNO é mestre SPI em modo 0. Os quadros de oito bytes usam CRC8, confirmação e bit de sequência. Em outra camada, pedidos e respostas são identificados por processo e token; assim uma resposta pode ser associada à solicitação correta. O sistema também precisa reconhecer erros e recuperar o enlace. Na evidência física houve um aviso SPI seguido de recuperação. Os resultados corretos não autorizam ignorar esse aviso nem atribuir uma causa elétrica sem medição. A estabilidade continuada ainda precisa ser investigada na bancada.

0–20 s: percorrer o caminho. 20–35 s: pedido/resposta e identificação. 35–50 s: recuperação observada.

Fonte: io_module/preempt_os_io; evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md

## 11 · 08:20–09:10 · Carregador

Quando a shell inicia um programa, o kernel consulta seu cabeçalho, valida os limites e prepara dados e contexto. O código é transferido em blocos de 32 palavras e conferido por checksum. Existe um único cache executável de 512 palavras. Trocar para outra imagem pode exigir recarregar esse cache, mas os dados e contextos dos processos continuam residentes. Portanto dez processos simultâneos não significam dez núcleos ou dez memórias independentes de instruções. Essa solução permite a demonstração com poucos recursos, ao custo de latência de carregamento entre imagens diferentes.

0–15 s: validação. 15–30 s: transferência. 30–50 s: cache compartilhado e custo.

Fonte: operating_system/preempt/process.cm: start_image/load_step

## 12 · 09:10–10:00 · Memória dos processos

Cada usuário recebe uma partição física de 96 palavras: 64 reservadas aos dados e 32 à pilha. São dez partições. No mapa atual, os endereços virtuais do usuário vão de 64 a 159 e o hardware traduz o acesso para o slot físico correspondente. Há restrição contra sair da partição de outro processo, mas a pilha não está isolada dos próprios globais dentro do slot. Um estouro pode corromper dados locais antes de alcançar o limite externo. Não há paginação, swap ou um sistema amplo de memória virtual.

0–20 s: tamanho e divisão. 20–35 s: tradução. 35–50 s: limite real do isolamento.

Fonte: operating_system/preempt/README.md; process.cm

## 13 · 10:00–10:50 · Pilhas

A pilha mantém o estado das chamadas: valores locais, informações necessárias à retomada e organização de frames conforme a convenção do compilador. Cada processo deve reencontrar sua própria pilha quando volta à CPU. Por isso salvar apenas o contador de programa não basta. SP e FP são restaurados com os registradores. O limite de 32 palavras exige programas pequenos. Nos testes documentados das vinte imagens a maior pilha observada foi de 14 palavras. Essa observação vale para os casos exercitados, não prova segurança para qualquer programa ou recursão arbitrária.

0–20 s: função da pilha. 20–35 s: vínculo com contexto. 35–50 s: medição e limite.

Fonte: operating_system/preempt/README.md; VALIDATION.md

## 14 · 10:50–11:40 · Contexto

O contexto salvo tem 35 palavras: 32 registradores, contador de programa, link e flags empacotadas. O hardware oferece o mecanismo de captura e retorno, enquanto o kernel mantém o contexto de cada processo. Quando um usuário sai por interrupção ou chamada de sistema, o núcleo recebe a causa, atualiza seu estado e preserva os valores. Para escolher outro processo, recupera seu contexto e retoma no ponto correto. A troca precisa preservar cálculo, decisões condicionais e chamadas pendentes; perder flags ou ponteiros de pilha produziria resultados errados mesmo que o PC estivesse correto.

0–15 s: componentes. 15–35 s: salvar e restaurar. 35–50 s: por que todos importam.

Fonte: operating_system/preempt/process.cm; COMMANDS.md: regs

## 15 · 11:40–12:30 · Interrupções

Três situações conduzem o usuário ao kernel: esgotar o quantum, pedir um serviço ou provocar uma falha. As causas não têm a mesma semântica. Uma chamada de sistema deve retomar depois da instrução que realizou a chamada. No timer, a retomada respeita a próxima instrução ainda a executar. Uma divisão em andamento termina antes da entrada no tratamento, evitando salvar um estado intermediário incorreto. A falha é tratada como erro daquele usuário. O hardware fornece esses eventos; a decisão sobre continuar, bloquear ou encerrar pertence ao código C-minus.

0–20 s: causas. 20–35 s: semântica de retomada. 35–50 s: mecanismo e política.

Fonte: operating_system/preempt/README.md; process.cm: user_return

## 16 · 12:30–13:20 · Temporizador

O quantum atual conta mil fronteiras seguras de instruções de usuário. Não são mil milissegundos e não são simplesmente mil ciclos de clock. Ao atingir o limite, o hardware salva o contexto e devolve o controle ao kernel. Isso permite interromper um programa que não chama yield. Kernel e shell privilegiada não são preemptados por esse mecanismo. O custo total também inclui serviços do kernel, transferência SPI e recarga do código. Por isso o quantum não representa uma garantia de tempo real nem uma medida direta de latência percebida no terminal.

0–20 s: unidade correta. 20–35 s: efeito da interrupção. 35–50 s: alcance e latência.

Fonte: operating_system/preempt/README.md

## 17 · 13:20–14:10 · Round-robin

O escalonador percorre os processos elegíveis em round-robin. Quem está pronto pode ganhar a CPU; quem espera entrada e saída não deve impedir os demais de avançar. Uma resposta permite que o processo volte à disputa. Término libera o processo para posterior reutilização do slot. A implementação ainda usa um estado interno para preparar lotes antes de liberá-los. A shell é PID zero, os usuários vão de um a dez e o identificador onze atende ao carregador, sem representar um décimo primeiro usuário. Toda essa escolha é feita pelo kernel em C-minus.

0–20 s: estados. 20–35 s: bloqueio e retorno. 35–50 s: PIDs e papel do kernel.

Fonte: operating_system/preempt/process.cm; COMMANDS.md

## 18 · 14:10–15:00 · Serviços do núcleo

Os programas pedem serviços por chamadas de sistema. input pode bloquear até chegar um valor; output também envolve entrada e saída e pode suspender temporariamente o usuário. exit registra o término e yield permite uma cessão voluntária, mas não é necessário para a preempção. fork copia as 96 palavras de dados e as 35 do contexto para um slot livre. O pai recebe o PID do filho e o filho recebe zero. fork é uma função disponível para programas C-minus e foi exercitado em simulação específica; não é um comando da shell nem requisito para iniciar o lote.

0–20 s: E/S e término. 20–35 s: yield e fork. 35–50 s: alcance da demonstração.

Fonte: operating_system/preempt/process.cm; COMMANDS.md

## 19 · 15:00–15:50 · Shell e arquivos

A shell interpreta comandos dentro da FPGA. Para arquivos oferece criação e edição com nano, leitura com cat, cópia, renomeação e remoção. O editor é simples, por linhas, com gravação explícita. O volume tem até quatro arquivos de 64 bytes e nomes de um a sete caracteres, num único diretório raiz. ps mostra processos; progs consulta o catálogo executável. São recursos diferentes: ls não é o catálogo de programas. Essa interface torna visíveis os gerenciamentos propostos no PC2, mas não pretende reproduzir todos os comandos, diretórios ou facilidades de um sistema Linux.

0–20 s: operações. 20–35 s: limites. 35–50 s: arquivos versus programas.

Fonte: operating_system/preempt/COMMANDS.md

## 20 · 15:50–16:40 · Dez programas

O catálogo atual tem dez programas originais e dez variantes automáticas. run all inicia os dez originais; run auto inicia as variantes com os valores atribuídos no próprio C-minus. Um lote exige dez slots livres. Os exemplos incluem soma, fatorial, Fibonacci, primo, busca, ordenação, MDC, matriz e carga. Os dois lotes começam pela carga, que recebe a primeira vez sem ganhar prioridade permanente. No modo interativo, send entrega um valor apenas quando o processo espera entrada. Na avaliação, o lote automático ajuda a observar alternância sem confundir preempção com tempo gasto aguardando digitação.

0–20 s: dois lotes. 20–35 s: carga primeiro. 35–50 s: por que usar o automático.

Fonte: operating_system/preempt/README.md; COMMANDS.md

## 21 · 16:40–17:30 · Preempção observada

No replay documentado do modelo, a carga foi o primeiro usuário executado, sofreu quatorze interrupções de quantum e terminou depois dos outros nove. Esse caso não depende de input ou yield. Ele distingue começar primeiro de monopolizar a CPU. Também distingue uma saída numérica do evento efetivo de término: output pode bloquear, depois o processo ainda precisa retomar e executar exit. Os números deste slide são observações do modelo da revisão atual. Não estou apresentando essa ordem ou essa contagem como uma medição capturada nas placas físicas.

0–20 s: observação do modelo. 20–35 s: preempção sem cooperação. 35–50 s: output versus exit.

Fonte: operating_system/preempt/VALIDATION.md

## 22 · 17:30–18:20 · Simulação e síntese

A validação registrada combina camadas. Sessenta testes de software passaram na atualização atual. Os lotes interativo e automático foram comparados entre modelo e RTL com valores canônicos e término com código zero. O Quartus registrou zero erros e doze avisos, com 3.765 elementos lógicos e todos os 46 blocos M9K utilizados. A ROM do kernel ocupa 8.192 de 8.192 instruções. O timing foi aprovado nos resumos auditados, mas os caminhos externos SPI permanecem em exceção. Estes são resultados documentados do desenvolvimento, não uma nova execução realizada ao preparar esta apresentação.

0–20 s: software e RTL. 20–35 s: síntese. 35–50 s: recursos e limite do timing.

Fonte: operating_system/preempt/VALIDATION.md

## 23 · 18:20–19:10 · Ensaio nas placas

O primeiro ensaio físico preemptivo foi registrado a partir da transcrição fornecida pelo usuário, em uma revisão anterior de dez imagens. Todas as dezesseis saídas numéricas esperadas chegaram, incluindo a sequência ordenada e o resultado da carga. Arquivos puderam ser lidos durante o lote. Houve um aviso SPI seguido de recuperação e intercalação de saídas no meio do texto da shell. O último ps ocorreu antes das últimas saídas, portanto falta confirmar todos os términos no final. O lote automático atual ainda precisa de ensaio físico; não devemos misturar essa pendência com os resultados positivos do RTL.

0–20 s: resultados físicos. 20–35 s: defeitos observados. 35–50 s: revisão e término pendentes.

Fonte: evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md

## 24 · 19:10–20:00 · Entrega e continuidade

O percurso conectou o compilador, o processador e os dispositivos a um núcleo C-minus que gerencia execução, memória, arquivos e entrada e saída. A base cooperativa permitiu validar serviços e contexto; o temporizador acrescentou recuperação automática da CPU. A entrega atual demonstra a arquitetura por testes de software e RTL e por um primeiro ensaio físico interativo. Restam alinhar com o professor a BIOS e a separação dos armazenamentos, concluir o ensaio físico da revisão automática, confirmar os estados finais verificar persistência após desligamento completo e investigar estabilidade e serialização do console. Essa é a fronteira entre o que já está demonstrado e o próximo desenvolvimento.

0–20 s: resultado integrado. 20–40 s: pendências concretas. 40–50 s: encerrar em 20:00.

Fonte: README.md; preempt/VALIDATION.md; tarefa03

## Matriz de avaliação

PC2: slides 2–4. Arquitetura e desenvolvimento: 5–7. BIOS: 8. HD emulado: 9. Comunicação: 10. Carga: 11. Memória/pilhas: 12–13. Contexto/interrupções/timer: 14–16. Escalonamento/serviços: 17–18. Shell/arquivos: 19. Programas/demonstração: 20–21. Simulação/síntese: 22. FPGA/Arduino: 23. Limites e continuidade: 24.

## Fontes locais

PC2: D:/Downloads/planejamento-microos-entrega_260930_225603.pdf

PC3: operating_system/preempt/README.md, VALIDATION.md, COMMANDS.md e process.cm; reports/03-sistemas-operacionais/02-evolucao-cminus/documentacao/01-visao-geral.md e evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md. Caminhos relativos à raiz do repositório.