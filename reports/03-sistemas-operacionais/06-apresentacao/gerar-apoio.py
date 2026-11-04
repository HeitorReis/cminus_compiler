from pathlib import Path
import json, html

ROOT=Path(__file__).resolve().parent
main=json.loads((ROOT/'slides-principais.json').read_text(encoding='utf-8'))
pages=[]
def add(summary,talk,extra,bridge,topics):
    i=len(pages)
    pages.append(dict(id=f'slide-{i+1}',title=main[i]['title'],summary=summary.split('|'),
        talk=talk.split('|'),extra=extra.split('|'),bridge=bridge,topics=topics.split(',')))

add('Apresentar o objetivo: um SO no nosso processador.|Conectar planejamento, desenvolvimento e testes.',
    'O microOS roda na CPU implementada na FPGA.|O kernel foi escrito em C-minus.|Nosso compilador transforma esse código em instruções.|O Arduino fornece comunicação e armazenamento.|O PC serve de terminal durante a execução.|Percurso da fala: ideia → mecanismos → comprovação.',
    'Kernel = núcleo do sistema operacional.|Uma CPU; vários processos alternando sua vez.',
    'Começar pela plataforma que já existia.', 'architecture,cpu,compiler')
add('Mostrar o ponto de partida.|Explicar por que executar um programa ainda não basta para ter um SO.',
    'Processador original de 32 bits.|ROM para instruções; RAM para dados.|Banco de registradores e operações de entrada e saída.|Na proposta PC2: RAM com apenas 64 posições.|Faltavam timer e interrupções completas.|Preservar a CPU; acrescentar os mecanismos necessários.',
    'ROM = código inicial do sistema.|RAM = valores modificados durante a execução.',
    'Apresentar os quatro gerenciamentos planejados.', 'cpu,boot,memory')
add('Explicar a proposta do PC2.|Organizar o SO em quatro gerenciamentos.',
    'Processos: criar, escolher, bloquear e encerrar.|Memória: reservar uma região para cada processo.|Arquivos: criar, ler, gravar, renomear e remover.|E/S: conversar com os dispositivos.|Núcleo monolítico: serviços reunidos no mesmo kernel.|Partições fixas: solução simples para poucos recursos.',
    'PCB = informações necessárias para acompanhar um processo.|Round-robin = alternância entre os processos prontos.',
    'Mostrar como a proposta evoluiu em etapas.', 'architecture,pcb,microfs')
add('Comparar cooperativo e preemptivo.|Mostrar o motivo da evolução.',
    'Primeiro: validar shell, arquivos e troca de contexto.|Cooperativo: a tarefa devolve a CPU voluntariamente.|Isso ocorre por yield, bloqueio ou término.|Um laço de cálculo pode segurar a CPU.|Preemptivo: o timer força o retorno ao kernel.|Assim, outro processo recebe a vez sem depender de yield.',
    'Cooperativo = esperar o programa colaborar.|Preemptivo = poder interromper o programa.|Decisões do SO ficaram no C-minus da FPGA.',
    'Separar as funções do PC, Arduino e FPGA.', 'cooperative,timer,scheduler')
add('Deixar claro onde o SO realmente executa.|Separar preparação e operação.',
    'PC: compila e programa as placas antes do ensaio.|Na operação: PC recebe texto e mostra respostas.|Arduino: transporta mensagens e acessa dispositivos.|FPGA: executa kernel, shell e programas.|Exemplo cat demo: a FPGA procura o arquivo.|O Arduino entrega os blocos solicitados.',
    'O Arduino não escolhe o próximo processo.|O computador não executa o escalonador durante a operação.',
    'Explicar como as fontes viram instruções.', 'architecture,terminal,spi')
add('Explicar a preparação dos programas.|Percorrer C-minus → AST/IR → assembly → binário.',
    'Flex reconhece palavras, números e símbolos.|Bison reconhece a estrutura da linguagem.|AST representa a estrutura do programa.|A análise semântica verifica tipos e escopos.|IR leva o programa ao back-end Python.|O back-end gera assembly; o assembler gera palavras binárias.',
    'Essas ferramentas rodam no PC.|Kernel e programas compilados rodam na FPGA.|Python é ferramenta de preparação; não é o SO da bancada.',
    'Mostrar os destinos das imagens produzidas.', 'frontend,backend,assembler')
add('Separar a imagem do kernel das imagens dos usuários.|Explicar o papel do Quartus.',
    'Kernel compilado: inicialização da ROM da FPGA.|Programas compilados: catálogo na flash do Arduino.|RTL: descrição do hardware em Verilog.|Quartus combina hardware e memórias.|SOF: arquivo usado para configurar a FPGA.|Firmware e FPGA precisam usar protocolos compatíveis.',
    'MIF descreve o conteúdo inicial da memória.|SOF configura a FPGA; não é um programa da shell.',
    'Distinguir a BIOS prevista da partida implementada.', 'images,flash,quartus')
add('Explicar a diferença entre o PC2 e o PC3.|Não apresentar a BIOS prevista como concluída.',
    'PC2: BIOS buscaria o próprio kernel no armazenamento.|PC3 atual: kernel já gravado na ROM da FPGA.|O reset inicia a execução dessa imagem.|O carregador posterior busca programas de usuário.|Carregar programa não é carregar o próprio kernel.|Aceitação dessa diferença: alinhar com o professor.',
    'BIOS prevista: rotina de partida e carga do sistema.|Partida atual: entrada no código já presente na ROM.',
    'Mostrar onde ficam programas e arquivos.', 'boot,images,loader')
add('Explicar flash, EEPROM e MicroFS.|Separar o meio físico da lógica de arquivos.',
    'Flash do Arduino: imagens dos executáveis.|EEPROM: arquivos persistentes do usuário.|MicroFS: lógica do sistema de arquivos em C-minus.|A FPGA controla nomes, tamanhos e operações.|O Arduino lê e grava blocos.|Na versão atual, catálogo e arquivos ficam separados.',
    'Criar texto com nano não cria um executável.|Até quatro arquivos; até 64 bytes cada.|Nome: sete caracteres e um terminador zero.',
    'Explicar o caminho das mensagens entre as placas.', 'flash,eeprom,microfs')
add('Percorrer terminal → Arduino → FPGA.|Explicar como os dados chegam com controle de erros.',
    'PC e UNO conversam por USB serial.|UNO e FPGA conversam por SPI.|SPI = Serial Peripheral Interface.|UNO é mestre: inicia a transferência e fornece o clock.|Quadros de oito bytes usam CRC8 e confirmação.|Bit de sequência evita entregar a mesma palavra duas vezes.|PID e token associam respostas aos pedidos.',
    'CRC8 verifica o quadro de comunicação.|Checksum verifica a imagem do programa.|Aviso SPI seguido de recuperação: observado na placa.',
    'Mostrar como essa comunicação carrega um programa.', 'terminal,spi,spi-rtl,io')
add('Explicar como run prepara um programa.|Diferenciar catálogo, carregador e cache.',
    'Consultar o header: informações da imagem.|Validar tamanho, entrada e quantidade de dados.|Reservar memória e preparar o contexto.|Trazer código da flash em blocos de 32 palavras.|Conferir o checksum ao terminar a carga.|Instalar o código no cache de 512 palavras.|Outra imagem pode exigir recarregar esse cache.',
    'Header: criado em Python; interpretado em C-minus.|Cache: memória gravável de instruções na FPGA.|Dados e contextos continuam preservados fora do cache.',
    'Explicar a região de dados de cada processo.', 'header,loader,checksum,cache')
add('Explicar a divisão da memória.|Mostrar o que o isolamento protege.',
    'Até dez usuários simultâneos.|Cada usuário recebe 96 palavras.|Divisão prevista: 64 de dados e 32 de pilha.|Endereços do usuário: 64 até 159.|O hardware traduz para a região física daquele processo.|Acesso fora da região gera falha.|Pilha e globais do mesmo processo não têm separação interna.',
    'Palavra = 32 bits; não confundir palavra com byte.|Não há paginação ou swap.|Dez processos e quatro arquivos são limites diferentes.',
    'Detalhar por que cada processo precisa de sua pilha.', 'memory,stack,pcb')
add('Explicar a pilha como memória das chamadas.|Conectar pilha e retomada do processo.',
    'Chamadas de função precisam guardar informações.|Variáveis locais podem ocupar espaço na pilha.|SP aponta para a posição atual da pilha.|FP ajuda a localizar o quadro da função.|Ao trocar processo, salvar também esses registradores.|Limite previsto: 32 palavras por usuário.|Nos testes das imagens: maior uso observado de 14 palavras.',
    'Quatorze palavras: observação dos testes, não garantia geral.|Estouro pode atingir os próprios dados do processo.',
    'Ampliar a explicação para todo o contexto.', 'stack,context')
add('Explicar contexto como o estado necessário para continuar.|Mostrar por que salvar só o PC seria insuficiente.',
    'Contexto completo: 35 palavras.|32 registradores: valores usados pelo programa.|PC: próxima posição de execução.|Link: informação ligada ao retorno de chamadas.|Flags: resultados de comparações e condições.|Hardware salva/restaura; kernel escolhe o processo.|Retomar com os mesmos valores de antes da pausa.',
    'SP e FP estão entre os 32 registradores.|r0 recebe retornos de chamadas de sistema.|ctx1 guarda o contexto do usuário atendido.',
    'Explicar os eventos que fazem voltar ao kernel.', 'context,pcb,scheduler')
add('Explicar três causas de entrada no kernel.|Separar mecanismo de hardware e decisão do SO.',
    'Timer: acabou a vez do usuário.|Syscall: usuário pediu um serviço.|Falha: usuário executou uma operação inválida.|Hardware salva o contexto e informa a causa.|Kernel decide se continua, bloqueia ou termina.|Syscall retoma após a instrução da chamada.|DIV termina antes da entrada na interrupção.',
    'cause 0: timer; cause 1: syscall; cause 2: falha.|Não confundir causa com número do serviço.|Em syscall, r1 identifica o serviço solicitado.',
    'Detalhar como o timer mede a vez do processo.', 'interrupts,syscalls,timer')
add('Explicar o quantum de mil fronteiras seguras.|Mostrar preempção sem colaboração do programa.',
    'Quantum = quantidade de execução antes de devolver a CPU.|Aqui: mil fronteiras concluídas de instruções do usuário.|Ao atingir o limite, salvar contexto e voltar ao kernel.|Não depende de input nem de yield.|Kernel e shell privilegiada não sofrem essa preempção.|Não são mil milissegundos.|E/S e recarga de código também acrescentam demora.',
    'Mil fronteiras não equivalem simplesmente a mil clocks.|O conjunto não oferece garantia de tempo real.',
    'Explicar quem recebe a CPU depois da interrupção.', 'timer,context,scheduler')
add('Explicar a alternância entre processos prontos.|Mostrar que esperar entrada não trava os demais.',
    'Round-robin: percorrer processos e distribuir a vez.|Pronto: pode executar quando for escolhido.|Executando: está usando a CPU.|Bloqueado: aguarda uma operação de E/S.|Resposta chegou: processo pode voltar a pronto.|Terminado: acabou; slot pode ser reutilizado.|PID 0: shell; PIDs 1 a 10: usuários.',
    'PID 11 identifica pedidos do carregador; não é outro usuário.|Uma CPU alterna processos; não são dez núcleos.',
    'Mostrar os serviços pedidos pelos programas.', 'scheduler,pcb,io,ps')
add('Explicar como o programa pede ajuda ao SO.|Usar input como exemplo de bloqueio e retomada.',
    'input: pedir um número e esperar a entrega.|output: solicitar a saída de um valor.|exit: informar término e código de resultado.|yield: devolver a CPU voluntariamente.|fork: criar filho copiando dados e contexto.|Pai recebe o PID do filho; filho recebe zero.|São funções C-minus; não comandos digitados na shell.',
    'Estado 3: bloqueado; estado 4: terminado.|Serviço 3: exit; são campos diferentes.|fork não é necessário para iniciar run all.',
    'Apresentar a interface de comandos e arquivos.', 'syscalls,fork,send')
add('Mostrar as operações de arquivos.|Separar listagem de arquivos e estado dos processos.',
    'nano: editor simples por linhas.|.c limpa o buffer; .w grava; .q sai sem gravar.|cat: ler conteúdo; cp: copiar.|mv: renomear; rm: remover.|ls: mostrar nome e tamanho dos arquivos.|ps: mostrar estado dos processos.|MicroFS: quatro arquivos de até 64 bytes.',
    'sh_save abre/cria, grava o buffer e fecha.|Nome: até sete caracteres mais zero final.|ls percorre quatro entradas; cada entrada usa dez posições.',
    'Mostrar os programas disponíveis para a demonstração.', 'shell,editor,fileio,filechange,microfs,ps')
add('Explicar as duas formas de iniciar os dez programas.|Apresentar a carga primeiro e o uso de send.',
    'Catálogo: dez originais e dez variantes automáticas.|run all: lote original; algumas tarefas pedem entrada.|run auto: valores já definidos nas fontes C-minus.|send PID valor: entregar número a quem espera input.|Os dois lotes começam por carga ou acarga.|Cada lote exige dez slots livres.|Falha na preparação: desfazer os novos processos do lote.',
    'Imagens 0–9: originais; 10–19: automáticas.|program + 9 encontra a carga: imagem 9 ou 19.|Nesse trecho, a variável pid guarda índice de imagem.',
    'Usar a carga para explicar a prova de preempção.', 'programs,batch,send')
add('Apresentar o resultado observado no modelo.|Separar saída numérica e término de processo.',
    'Carga recebe a primeira vez no lote atual.|No modelo, ela sofreu 14 interrupções de quantum.|Outros processos terminaram antes dela.|A carga terminou por último.|Sem depender de input ou yield.|Isso mostra alternância durante cálculo contínuo.|Um OUTPUT ainda pode ser seguido pelo epílogo e exit.',
    'Esses 14 quantums foram observados no modelo.|Não apresentar essa contagem como medição física.',
    'Reunir as diferentes camadas de validação.', 'validation,timer,ps')
add('Apresentar as verificações já registradas.|Distinguir teste de software, RTL e síntese.',
    'Software: registro de 60 testes aprovados.|Modelo e RTL: lotes interativo e automático comparados.|Conferência de valores e término com código zero.|Quartus: zero erros e 12 avisos.|Uso: 3.765 elementos lógicos; 46 de 46 M9K.|ROM do kernel: 8.192 de 8.192 instruções.|São resultados documentados do desenvolvimento.',
    'Timing interno aprovado não certifica eletricamente o SPI.|Não dizer que esses testes foram repetidos nesta apresentação.',
    'Separar esses resultados do ensaio nas placas.', 'validation,quartus')
add('Mostrar o que foi observado fisicamente.|Apontar as verificações ainda pendentes.',
    'Ensaio anterior: dezesseis saídas numéricas corretas.|Arquivos foram lidos durante o lote.|Aviso SPI seguido de recuperação.|Saídas concorrentes quebraram algumas linhas do console.|O último ps ocorreu antes das últimas saídas.|Falta ps final confirmando todos os términos.|Lote automático atual ainda precisa de ensaio físico.',
    'Log físico anterior: catálogo de dez imagens.|Não misturar seus PIDs com a ordem atual.|OUTPUT correto não equivale a todos os processos encerrados.',
    'Encerrar com a entrega integrada e os próximos passos.', 'validation,spi,ps')
add('Fechar a ligação entre compilador, CPU e dispositivos.|Separar resultado entregue e trabalho pendente.',
    'Kernel, shell e escalonador em C-minus na FPGA.|Arduino fornece comunicação e armazenamento.|Cooperativo validou serviços e contexto.|Preempção permitiu recuperar a CPU durante cálculos.|Alinhar a BIOS e a separação dos armazenamentos.|Concluir lote automático físico e ps final.|Verificar persistência após desligamento completo.|Investigar estabilidade SPI e organização das linhas do console.',
    'Resumo final: mecanismos no hardware; políticas no kernel.|Perguntas técnicas: consultar os apoios depois da página 24.',
    'Abrir o índice de consulta, se houver perguntas.', 'architecture,boot,validation')

summaries=[
 'O microOS executa na FPGA, usando nosso processador e compilador.|Vou mostrar a ideia, o desenvolvimento e as provas de funcionamento.',
 'A CPU já executava programas de 32 bits.|Para receber um SO, precisava de memória e mecanismos de controle.',
 'O PC2 planejou processos, memória, arquivos e E/S.|Esses serviços seriam reunidos em um kernel pequeno.',
 'Primeiro, as tarefas devolviam a CPU voluntariamente.|Depois, o timer passou a interromper tarefas sem depender dessa colaboração.',
 'A FPGA executa o SO; o Arduino fornece dispositivos.|O PC prepara as imagens e depois serve de terminal.',
 'Nosso compilador transforma C-minus em instruções da CPU.|A compilação acontece no PC; a execução acontece na FPGA.',
 'O kernel vai para a ROM; os programas vão para a flash.|O Quartus produz a configuração da FPGA.',
 'A proposta previa carregar o kernel do armazenamento.|Na versão atual, o kernel já está na ROM.',
 'A flash guarda programas; a EEPROM guarda arquivos.|O MicroFS organiza esses arquivos dentro do kernel C-minus.',
 'O terminal chega ao Arduino por USB serial.|O Arduino troca pedidos e respostas com a FPGA por SPI.',
 'O carregador valida e prepara o programa escolhido.|O código vem da flash e ocupa o cache compartilhado da FPGA.',
 'Cada processo recebe uma região de 96 palavras.|São 64 para dados e 32 para pilha.',
 'A pilha guarda informações usadas nas chamadas de função.|Cada processo precisa recuperar sua própria pilha ao retomar.',
 'O contexto guarda o estado necessário para continuar.|São 35 palavras: registradores, PC, link e flags.',
 'Timer, syscall e falha podem devolver o usuário ao kernel.|O hardware informa a causa; o kernel decide o tratamento.',
 'O quantum conta mil fronteiras seguras de instruções.|Ao esgotá-lo, o hardware devolve a CPU ao kernel.',
 'O round-robin distribui a vez entre os processos prontos.|Quem espera E/S deixa os outros avançarem.',
 'Os programas pedem serviços ao kernel por syscalls.|Esses serviços incluem E/S, término, yield e fork.',
 'A shell oferece comandos de arquivos e processos.|O MicroFS admite quatro arquivos de até 64 bytes.',
 'Há dez programas originais e dez automáticos.|Cada lote inicia dez processos, começando pela carga.',
 'No modelo, a carga começou primeiro e terminou por último.|Ela sofreu 14 interrupções, sem depender de input ou yield.',
 'Os registros incluem testes de software, modelo e RTL.|O Quartus também verificou a construção do hardware.',
 'O ensaio físico anterior recebeu as 16 saídas esperadas.|Ainda faltam confirmações da revisão mais recente nas placas.',
 'Compilador, CPU e dispositivos formam um SO em C-minus na FPGA.|Restam alinhar requisitos de partida e concluir verificações físicas.'
]
for p,s in zip(pages,summaries):p['summary']=s.split('|')
assert len(pages)==len(summaries)==24
topics=[]
for name in ['kernel','hardware','ferramentas']:
    topics+=json.loads((ROOT/f'apendice-{name}.json').read_text(encoding='utf-8'))
explanations={
'architecture':['Kernel = núcleo do SO.','FPGA executa as decisões em C-minus.','UNO acessa dispositivos; PC apresenta o terminal.'],
'loader':['Consultar e validar o header.','Preparar dados e contexto.','Instalar blocos de código no cache.'],
'checksum':['Somar as palavras válidas do programa.','Comparar com o valor recebido no header.','Valor diferente: recusar a imagem com erro.','Não confundir com CRC8 dos quadros SPI.'],
'pcb':['PCB aparece como vetores paralelos.','O PID escolhe a posição em cada vetor.','Guardar estado, imagem, pai, resultado e contexto.'],
'scheduler':['Percorrer PIDs em ordem circular.','Escolher apenas processos prontos.','Garantir a imagem correta no cache.','Restaurar o contexto e executar.'],
'cooperative':['A tarefa cede, bloqueia ou termina.','suspend salva seu contexto e volta ao kernel.','Sem essas devoluções, uma tarefa pode segurar a CPU.'],
'syscalls':['cause 1 indica uma chamada de sistema.','ctx1[1] é r1: número do serviço.','Serviços: 1 input; 2 output; 3 exit; 4 fork; 5 yield.','ctx1[2] é r2: argumento.','ctx1[0] é r0: resultado entregue ao usuário.'],
'fork':['Procurar um slot livre.','Copiar 96 palavras de dados e 35 de contexto.','Pai recebe PID do filho; filho recebe zero.','Não cria memória física adicional.'],
'io':['Enviar operação, PID e token.','A resposta precisa combinar com o pedido.','Concluir a operação e liberar o processo bloqueado.','Token de pedido e sequência SPI são campos diferentes.'],
'microfs':['Quatro entradas de arquivo.','Cada entrada ocupa dez posições.','Oito posições: nome com terminador zero.','Posição 8: tamanho; posição 9: uso.','commit solicita a gravação dos metadados.'],
'fileio':['file_open com modo 1 abre ou cria.','file_io com write 1 grava o conteúdo.','file_close libera o handle.','sh_save reúne essas três operações.'],
'filechange':['slot × 10 encontra a entrada do arquivo.','Copiar oito posições do nome substituto.','Nome preenchido: renomear.','Nome vazio: zerar tamanho e uso.','commit persiste a alteração.','Remoção lógica; não apaga todos os bytes do conteúdo.'],
'shell':['Texto chega ao buffer da FPGA.','sh_parse reconhece comando e argumentos.','sh_command escolhe a operação.','Arduino não interpreta comandos da shell.'],
'editor':['nano edita um buffer de texto.','.c limpa; .w grava; .q cancela.','Limpar o buffer ainda não altera a EEPROM.','cp lê a origem e salva no destino.'],
'batch':['batch[0] = 1 ativa a preparação do lote.','start_image marca os novos processos com estado 5.','program + 9 escolhe carga ou acarga primeiro.','Falha: não tentar as imagens seguintes.','Sucesso: converter estados 5 para prontos.','Erro: converter estados 5 para slots livres.','batch[0] = 0 encerra a preparação.'],
'send':['filename contém o PID em texto.','newname contém o valor em texto.','Validar PID entre 1 e 10.','Exigir syscall 1 e estado 3: espera de input.','(pid − 1) × 35 encontra r0 no contexto.','Gravar o valor; limpar syscall; marcar pronto.','O escalonador decide quando ele volta a executar.'],
'ps':['Consultar state[pid].','1 pronto; 2 executando; 3 E/S; 4 terminado.','exitcode zero significa término normal.','sh_message recebe índice da tabela de textos.','sh_put(10) acrescenta uma quebra de linha.'],
'cpu':['CPU original preservada.','CLOCK_50 alimenta os mecanismos.','Wrapper divide o clock para a CPU.','Perfil atual: CPU a 10 kHz.'],
'boot':['Reset leva ao início da ROM.','ROM já contém o kernel compilado.','Não busca o próprio kernel no HD.','BIOS prevista no PC2 continua diferente da partida atual.'],
'cache':['Banco gravável de 512 palavras de instrução.','Guardar a imagem de usuário que vai executar.','Outra imagem pode substituir esse código.','Dados e contextos continuam em outras regiões.','Carga controlada pelo SO; não cache automático convencional.'],
'memory':['Cada usuário acessa sua janela de 96 palavras.','Endereço virtual: 64 a 159.','Endereço físico: base do slot + endereço − 64.','Acesso fora do limite gera falha.','Pilha ainda pode atingir os próprios globais.'],
'stack':['64 palavras para dados; 32 para pilha.','SP e FP começam em 159.','Chamadas usam a pilha conforme a convenção do compilador.','Salvar registradores preserva seus ponteiros.'],
'context':['32 registradores mais PC, link e flags.','Total de 35 palavras.','RTL percorre as posições para salvar e restaurar.','Kernel escolhe os contextos de origem e destino.'],
'interrupts':['Timer, syscall ou falha levam ao kernel.','ARM prepara os contextos usados na interrupção.','Syscall salva PC + 1.','Timer salva o ponto da próxima instrução.','Divisão termina antes da entrada no tratamento.'],
'timer':['Contar fronteiras concluídas do usuário.','Quantum atual: 1.000 fronteiras.','Ao expirar, devolver a CPU ao kernel.','Não contar como milissegundos.','Kernel e shell privilegiada não são preemptados.'],
'spi-rtl':['FPGA recebe SPI como escrava.','Conferir assinatura, flags e CRC8 do quadro.','Confirmar a palavra recebida.','Bit alternado evita duplicar a entrega.'],
'quartus':['Integrar CPU, memórias e extensões Verilog.','QSF seleciona chip, fontes e atribuições.','SDC define restrições de tempo.','SOF configura a FPGA.','Timing interno não prova a qualidade elétrica do SPI.'],
'header':['Python cria um vetor de 32 palavras.','Guardar assinatura, versão, código, entrada e dados.','Guardar checksum e índice da imagem.','C-minus pede o header por request(11, program).','Conferir limites antes de preparar o processo.','Nome começa na posição 8 do header.'],
'flash':['Catálogo de programas na flash do Arduino.','PROGMEM mantém arrays fora da SRAM.','Blocos iguais podem compartilhar o mesmo armazenamento.','Firmware entrega header, código ou dados quando solicitado.'],
'eeprom':['Armazenamento persistente dos arquivos.','Dois bancos permitem publicar uma nova versão.','Gravar, verificar e só então publicar o marcador.','CRC16 e sequência ajudam a validar o banco.','Ensaio físico de desligamento ainda pendente na revisão.'],
'spi':['SPI = Serial Peripheral Interface.','UNO mestre; FPGA escrava.','Modo 0; 125 kHz; quadros de oito bytes.','CRC8 detecta alteração no quadro.','Confirmação e sequência controlam entrega e repetição.'],
'terminal':['Serial a 115200 baud no UNO.','Coletar uma linha e responder ao pedido.','Preservar PID e token da solicitação.','Comando da shell é interpretado depois, na FPGA.'],
'compiler':['Fontes C-minus são compiladas no PC.','Front-end produz AST e IR.','Back-end Python produz assembly.','Assembler produz instruções binárias.'],
'images':['Combinar kernel.cm, process.cm e shell.cm.','Compilar e conferir limites de código e dados.','Gerar ROM e RAM em HEX/MIF.','Quartus incorpora as imagens ao projeto.'],
'programs':['Dez programas originais mais dez automáticos.','Automáticos substituem input por valores no C-minus.','Não há entradas fictícias geradas pelo Arduino.','No máximo dez usuários ativos de cada vez.'],
'validation':['Conferir valores e códigos de término.','Comparar modelo e RTL com as mesmas imagens.','Diferenciar simulação e placa física.','Resultados apresentados são registros anteriores.'],
'frontend':['Flex reconhece tokens.','Bison reconhece a estrutura sintática.','AST representa o programa.','Semântica verifica nomes, tipos e escopos.','Implementação do front-end em C.'],
'backend':['Ler a representação intermediária.','Gerar instruções em assembly.','Organizar registradores, chamadas e frames.','Implementação em Python no PC.'],
'assembler':['Reconhecer a instrução assembly e seus operandos.','Codificar campos na palavra de 32 bits.','Conferir concordância com a ISA do processador.']}
for t in topics:
    bullets=explanations[t['id']]
    pages.append(dict(id='apoio-'+t['id'],title=t['title'],summary=bullets[:2],talk=bullets[2:] or bullets,
        extra=[f'{p["language"]} · {p["module"]}' for p in t['panels']],
        sources=[p['file'] for p in t['panels']],bridge='Voltar ao slide da apresentação.',topics=[]))

css='''
*{box-sizing:border-box} :root{color-scheme:dark;--bg:#0a121d;--panel:#122431;--text:#eff6f5;--muted:#abc0ca;--line:#314e5a;--accent:#89ecd8;--font:20px}body{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,Segoe UI,sans-serif;font-size:var(--font);line-height:1.55}body.light{color-scheme:light;--bg:#f4f6f1;--panel:#e4eee8;--text:#152b31;--muted:#425f69;--line:#adbfba;--accent:#075d52}button,input{font:inherit}button{min-height:52px;min-width:52px;padding:10px 15px;border:1px solid var(--line);border-radius:12px;color:var(--text);background:var(--panel);touch-action:manipulation;cursor:pointer}button:disabled{opacity:.35}button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:3px}header{position:sticky;top:0;z-index:3;background:var(--bg);border-bottom:1px solid var(--line);padding:10px max(12px,env(safe-area-inset-left));display:flex;justify-content:space-between;align-items:center;gap:8px}header span{font-size:15px;font-variant-numeric:tabular-nums}.tools{display:flex;gap:6px}.tools button{padding:6px 11px;font-size:16px}main{max-width:640px;min-height:100svh;margin:0 auto;padding:22px 20px calc(115px + env(safe-area-inset-bottom))}.page[hidden]{display:none}h1{font-size:clamp(28px,7vw,38px);line-height:1.15;letter-spacing:-.7px;margin:10px 0 25px}h2{font-size:16px;text-transform:uppercase;letter-spacing:.08em;color:var(--accent);margin:0 0 12px}ul,ol{padding-left:26px;margin:0}li{padding-left:4px;margin-bottom:13px;overflow-wrap:anywhere}li::marker{color:var(--accent);font-weight:600}.summary{padding:20px 18px;background:var(--panel);border-left:4px solid var(--accent);border-radius:0 12px 12px 0;margin-bottom:26px}.summary li:last-child{margin-bottom:0}.summary li{font-weight:600}.talk{margin:0 0 26px}.tag{font-size:15px;color:var(--muted)}details{border-top:1px solid var(--line);padding:14px 0}summary{min-height:48px;cursor:pointer;font-size:18px;color:var(--accent);padding:8px 0}details ul{margin-top:10px}.bridge{margin-top:22px}.bridge li{color:var(--muted)}.topic-links{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}.topic-links button{font-size:17px;text-align:left}.sources li{font-size:15px;font-family:Consolas,monospace}.bottom{position:fixed;bottom:0;left:0;right:0;z-index:4;background:var(--bg);border-top:1px solid var(--line);padding:10px 12px calc(10px + env(safe-area-inset-bottom));display:flex;justify-content:center;gap:10px}.bottom button{flex:1;max-width:250px}.bottom #return{max-width:100px;font-size:16px}#next{background:var(--accent);color:var(--bg);font-weight:700}dialog{width:min(100%,640px);height:90svh;margin:auto;padding:0;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:16px}dialog::backdrop{background:#000b}.index-head{position:sticky;top:0;background:var(--bg);padding:14px;z-index:2;border-bottom:1px solid var(--line)}.index-top{display:flex;justify-content:space-between;align-items:center;gap:10px}input{width:100%;min-height:52px;background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:8px;padding:10px;margin-top:12px}.index-list{padding:12px}.index-item{display:block;width:100%;text-align:left;margin:0 0 12px;padding:16px}.index-item strong{display:block;font-size:19px}.index-item ul{font-size:16px;color:var(--muted);margin-top:10px}.index-item li{margin-bottom:5px}#empty{padding:20px;color:var(--muted)}#live{position:absolute;left:-10000px}.page{animation:arrive .2s ease}@keyframes arrive{from{opacity:.5;transform:translateY(5px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){*{animation:none!important;scroll-behavior:auto!important}}@media(min-width:700px){body{background:var(--panel)}header{max-width:680px;margin:auto}main{background:var(--bg);border-left:1px solid var(--line);border-right:1px solid var(--line)}.bottom{max-width:680px;margin:auto}}@media print{@page{size:A4 portrait;margin:15mm}header,.bottom,dialog,.topic-links{display:none!important}body,main{background:white;color:black;font-size:14pt;padding:0;border:0;max-width:none}article.page{display:block!important;break-before:page;animation:none}article.page:first-child{break-before:auto}.summary{background:#eee;color:black;break-inside:avoid}h2,li::marker{color:#183b37}details{display:block}details>ul{display:block}li{margin-bottom:5px}h1{font-size:24pt}.tag,.bridge li{color:#333}}
'''
E=html.escape
all_titles={t['id']:t['title'] for t in topics}
def ul(items,ordered=False):
    tag='ol' if ordered else 'ul'
    return '<'+tag+'>'+''.join('<li>'+E(x)+'</li>' for x in items)+'</'+tag+'>'
sections=[]
for i,p in enumerate(pages):
    number=f'{i+1:02d} / 24' if i<24 else f'Apoio {i-23:02d} / 39'
    window=f'{i*50//60:02d}:{i*50%60:02d}–{(i+1)*50//60:02d}:{(i+1)*50%60:02d} · referência de 50 s' if i<24 else 'Consulta técnica · fora dos vinte minutos'
    refs=''.join(f'<button data-topic="{x}">{E(all_titles[x])}</button>' for x in p['topics'])
    sources='<details><summary>Arquivos de origem</summary>'+ul(p.get('sources',[]))+'</details>' if 'sources' in p else ''
    sections.append(f'<article class="page" id="{p["id"]}" hidden><div class="tag">{number} · {E(window)}</div><h1>{E(p["title"])}</h1><section class="summary"><h2>Resumo da fala</h2>{ul(p["summary"])}</section><section class="talk"><h2>O que explicar</h2>{ul(p["talk"],True)}</section><details><summary>Se o professor perguntar</summary>{ul(p["extra"])}</details>{sources}<div class="topic-links">{refs}</div><section class="bridge"><h2>Próxima ideia</h2>{ul([p["bridge"]])}</section></article>')
js=r'''
const pages=DATA,$=s=>document.querySelector(s),articles=[...document.querySelectorAll('.page')];let current=0,origin=0,trail=[];
function save(k,v){try{localStorage.setItem('microos-apoio-'+k,v)}catch(e){}}
function load(k){try{return localStorage.getItem('microos-apoio-'+k)}catch(e){return null}}
function render(){articles.forEach((a,i)=>a.hidden=i!==current);$('#counter').textContent=current<24?`Slide ${current+1} / 24`:`Apoio ${current-23} / 39`;$('#prev').disabled=current===0;$('#next').disabled=current===pages.length-1;$('#return').hidden=current<24;$('#live').textContent=pages[current].title;history.replaceState(null,'','#'+pages[current].id);save('page',pages[current].id);window.scrollTo(0,0)}
function go(i){current=Math.max(0,Math.min(pages.length-1,i));if(current<24){origin=current;trail=[]}render()}
function topic(id){const i=pages.findIndex(p=>p.id==='apoio-'+id);if(i<0)return;if(current<24){origin=current;trail=[]}else trail.push(current);current=i;render()}
function back(){if(current>=24){current=trail.length?trail.pop():origin;render()}}
$('#prev').onclick=()=>go(current-1);$('#next').onclick=()=>go(current+1);$('#return').onclick=()=>{current=origin;trail=[];render()};
document.addEventListener('click',e=>{const b=e.target.closest('[data-topic]');if(b)topic(b.dataset.topic)});
const dialog=$('#index');function list(){const q=$('#search').value.toLocaleLowerCase('pt-BR');let n=0;$('#indexList').innerHTML='';pages.forEach((p,i)=>{if(q&&!`${p.title} ${p.summary.join(' ')} ${p.talk.join(' ')}`.toLocaleLowerCase('pt-BR').includes(q))return;n++;const b=document.createElement('button');b.className='index-item';const strong=document.createElement('strong');strong.textContent=(i<24?`${String(i+1).padStart(2,'0')}. `:`A${String(i-23).padStart(2,'0')}. `)+p.title;b.append(strong);const ul=document.createElement('ul');p.summary.forEach(text=>{const li=document.createElement('li');li.textContent=text;ul.append(li)});b.append(ul);b.onclick=()=>{if(i>=24&&current<24){origin=current;trail=[]}go(i);dialog.close()};$('#indexList').append(b)});$('#empty').hidden=n>0}
$('#menu').onclick=()=>{$('#search').value='';list();dialog.showModal();$('#close').focus()};$('#close').onclick=()=>dialog.close();$('#search').oninput=list;
let font=Number(load('font'))||20;function textSize(delta){font=Math.max(18,Math.min(28,font+delta));document.documentElement.style.setProperty('--font',font+'px');save('font',font)}$('#larger').onclick=()=>textSize(2);$('#smaller').onclick=()=>textSize(-2);textSize(0);
if(load('theme')==='light')document.body.classList.add('light');$('#theme').onclick=()=>{document.body.classList.toggle('light');save('theme',document.body.classList.contains('light')?'light':'dark')};
addEventListener('keydown',e=>{if(dialog.open||e.target.closest('button,input,summary'))return;if(e.key==='ArrowRight')go(current+1);if(e.key==='ArrowLeft')go(current-1);if(e.key==='Escape')back()});
let touch;addEventListener('touchstart',e=>{touch={x:e.changedTouches[0].clientX,y:e.changedTouches[0].clientY}},{passive:true});addEventListener('touchend',e=>{if(dialog.open||!touch||e.target.closest('button,input,summary'))return;const dx=e.changedTouches[0].clientX-touch.x,dy=e.changedTouches[0].clientY-touch.y;if(Math.abs(dx)>90&&Math.abs(dy)<50)go(current+(dx<0?1:-1))},{passive:true});
function fromHash(){const from=Number(new URLSearchParams(location.search).get('slide'));if(from>=1&&from<=24){origin=from-1;trail=[]}const id=location.hash.slice(1)||load('page');const n=pages.findIndex(p=>p.id===id);if(n>=0){current=n;if(n<24)origin=n}render()}addEventListener('hashchange',fromHash);fromHash();
'''.replace('DATA',json.dumps(pages,ensure_ascii=False))
doc='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#0a121d"><title>microOS · apoio do apresentador</title><style>'+css+'</style></head><body><header><button id="menu" aria-label="Abrir índice com resumos">Índice</button><span id="counter"></span><div class="tools"><button id="smaller" aria-label="Diminuir texto">A−</button><button id="larger" aria-label="Aumentar texto">A+</button><button id="theme" aria-label="Alternar fundo claro e escuro">◐</button></div></header><main>'+''.join(sections)+'</main><nav class="bottom" aria-label="Navegação por páginas"><button id="prev">← Anterior</button><button id="return" hidden>Voltar</button><button id="next">Próxima →</button></nav><dialog id="index" aria-label="Índice e resumos"><div class="index-head"><div class="index-top"><strong>Índice · resumos</strong><button id="close">Fechar</button></div><input id="search" type="search" placeholder="Buscar slide ou assunto" aria-label="Buscar slide ou assunto"></div><div id="indexList" class="index-list"></div><ul id="empty" hidden><li>Nenhum assunto encontrado.</li></ul></dialog><div id="live" aria-live="polite"></div><script>'+js+'</script></body></html>'
(ROOT/'apoio-apresentador-retrato.html').write_text(doc,encoding='utf-8')
print(f'{len(pages)} páginas: 24 de fala + {len(topics)} de consulta; HTML retrato offline')
