---
title: Dez programas no Arduino, microOS C-minus preemptivo na FPGA
status: active
created: 2026-11-02
last_updated: 2026-11-20
---

## Objetivo e divisao obrigatoria

CPU original na FPGA executa kernel, shell, loader, escalonador, fork e politica
de arquivos em C-minus. UNO fornece caracteres, blocos EEPROM e catalogo
imutavel de instrucoes nativas em PROGMEM. PC so compila/programa offline e
serve de terminal durante a operacao. Nao delegar interpretacao ao Arduino.

## Backup antes de editar

`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_205147_shell-cooperativa-validada/`
contem ZIP, manifesto e README de retorno. 9685 arquivos; ZIP436858818 bytes;
SHA256 `d8a23e9bd90af83ac1f96e76d5012bd7197e6ec493271b0521146829cc0c53e5`.
Todos os hashes internos verificados. Inclui Git, dirty/untracked, imagens e
ferramentas; exclui reference/ sem leitura e locks Quartus. Nao captura EEPROM
fisica/estado vivo da FPGA. Restaurar numa pasta vazia, sem sobrescrever atual.
A primeira tentativa de snapshot anterior falhou em lock: nao e checkpoint valido.

## Estado atual (apos primeiro lote fisico e inclusao de automaticos)

- Ramo codex/microos-preemptivo, sem commit. Kernel/shell/loader/fork em
  C-minus; perfil PreemptOS_EP4CE10. Mesmo P1 11/7/2/3 e SDC. Sem alteracao
  de ISA, RTL sintetizavel ou compilador compartilhado nesta atualizacao.
- Usuario forneceu primeiro lote fisico interativo:16 saidas corretas dos
  dez programas, ls/cat funcionam durante o lote, demo contem B. Evidencia:
  reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md.
  Falta ps apos ultimas saidas para provar todos os terminos. Um PID pronto
  apos output pode ainda precisar retomar e executar epilogo/exit.
- WARN SPI_BAD113 seguido de SPI_RECOVERED: erro transitorio registrado,
  causa nao determinada pelo log. Log sozinho nao expoe eventos de timer.
- Defeito real de apresentacao: OUTPUT pode entrar entre chunks32 da shell,
  quebrando palavras. Ainda nao corrigido. Nao confundir com calculo incorreto.
- Antes de alterar foi salvo checkpoint PARCIAL de fontes/SDC/QSF/QPF/MIF/
  catalogo/sketch/SOF do primeiro lote,40 hashes verificados, em
  D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_preemptivo-primeiro-lote-fontes-imagem/.
  Nao inclui workspace completo,Git ou EEPROM; backup completo anterior segue acima.

## Implementacao atual

- Catalogo20: indices0..9 originais inalterados em compiler/docs/input/cminus;
  indices10..19 fontes extras editaveis preempt/programs_auto/*.cm.
  Nomes automaticos:asoma,afat,afib,aprimo,amaior,abusca,abubble,amdc,amatriz,acarga.
  Presets10,5,10,29,15,48/18 atribuidos no codigo C-minus da FPGA.
- run all preserva dez interativos; run auto inicia dez automaticos sem send.
  Ambos criam carga/acarga primeiro: ordem9,0..8/19,10..18. Em boot limpo
  PID1carga,2soma,3fat,4fib,5primo,6maior,7busca,8bubble,9mdc,10matriz.
  Catalogo/sketch iguais; atualizar somente SOF para esta ordem.
  run soma/run asoma escolhem por inicio; pode misturar individuais, ate dez
  ativos. Lote exige dez slots livres. Nao muda processos em andamento.
- sh_program percorre20 headers; sh_run reconhece all/auto exatamente por
  quatro ASCII base128 e quintoNUL, preparando lote antes de liberar.
- suspend() exclusivo da shell salva ctx0; usuarios TRAP salvam ctx1 pelo
  hardware. Removido ramo legado para caber selecao na ROM existente.
- Kernel8192/8192,estaticos1489/1536;nenhuma instrucao livre.
  task1/task2 do ABI hw_entry generico sao stubs return nao usados,liberando
  espaco para primeiro start_image da carga; kernel so inicia task0. ROM8192+RAM3072+cache512:46/46 M9K.
  Dez slots96 palavras em1536..2495; virtual64..159,SP/FP159,64dados+32pilha.
  Shell2496..2783,kernel2784..3071. Contexto35. Slot nao separa pilha de globais.
- Timer1000 fronteiras seguras, kernel nao preemptado; C-minus escolhe PID.
  Syscall salva PC+1,timer/falha proxima instrucao,DIV termina antes de trap.
- PID0shell,1..10usuarios,11loader. Cache unico512 recarrega entre imagens,
  dados/contextos continuam privados. Loader chunks32 e checksum/header.
- fork syscall4: copia96dados+35contexto,retornaPID no pai/0filho,PPID preservado.
- Novo catalogo inicialmente nao cabia33160/32256flash. Compartilhar arrays
  PROGMEM identicos economizou5436bytes. Compile final27724flash/1351SRAM,
  697bytes restantes. Sem input artificial no Arduino. Nao precisa outra
  placa/moduloSD. Firmware consoleversion3, par com SOFpreemptivo atualizado.
- Fontes originais/ABI preservadas; novos builds podem reordenar spills por
  iteracao de sets do backend. Nao prometer identidade binaria entre builds.

## Validacao real desta atualizacao

- WSL unittest discover preempt:60 PASS,74.165s;15 catalogo/compilador.
  Maior pilha observada nas20 imagens14/32. Novo teste loteauto completa sem
  syscallinput e em seguida soma interativa recebe send na mesma sessao.
  Mistura individual,rollback de lote semslots,autox/allx rejeitados PASS.
- Harness sketch real com arrays deduplicados:20 headers/codigo/dados e
  padding/erros/recuperacao,sem escritasEEPROM em catalogo PASS.
- run_preempt_kernel.py: interativo884bytes/9linhas iguais modelo/RTL PASS.
  --auto:569bytes/2linhas (run auto,ps),sem send,dez resultados iguais PASS.
  Comparados ROM/RAM/catalogo finais byte a byte aos usados em ambos os runs.
- Quartus canonico:0erros/12avisos,3765LEs,46/46M9K,0virtualpins.
  SetupCLOCK50+2.292ns/CPU+4.082ns,holdmin+0.165ns;30resumos nao negativos,
  auditoriaTimeQuest PASS. Caminhos externosSPI seguem em excecao.
- SOF atual preempt_os_ep4ce10_output/PreemptOS_EP4CE10.sof, SHA256
  5c41cb15f8479a11f9b2bdb8d1db048eb8e7513a60989eabc086ce931a99e028.
  delivery_sha256.json registra60 hashes atuais. Frozen preempt_fit_timing
  e SOF e7f99... sao historicos anteriores, nao o kernel automatico atual.
- Validade antiga registrada em preempt/VALIDATION.md:71 testes cooperativos,
  45cenariosRTL/55checks/wrapper,assembler/make analise. Nao repetidos sem
  mudanca nessas fontes. Tentativa preempt_fit_verified falhou timing:nao usar.
- Agente catalogo01a19f45-38c2-78e1-a698-b83cdb453fe2 entregou componentes;
  revisou em leitura os arquivos do integrador. Dois P2 de validacao foram
  corrigidos: oraclecanonico+exit0 no runner/RTL e rollbackcomslotsFREE
  preservando tarefaexistente. Novos testes PASS; agente encerrado. Ambos os RTLs foram repetidos
  com oraclecanonico e exitcode0 e passaram (569auto/884interativo).

## Proximo passo e pendencias

Carregar Arduino preempt_os_io e SOF atualizado, depois reset coordenado.
progs deve listar20. run auto, aguardar16valores e ps todosencerrados.
Depois run all para escolher modo interativo sem regravar; aguardar slotslivres.
Guia em operating_system/preempt/README.md. Nao mudar fios nem formatar volume.
Ainda falta ensaio fisico automatico,ps finalinterativo,persistencia apos
poweroff,estabilidadeSPI/latencia e serializacao completa das linhas do console.
Nenhum upload fisico foi executado pelo agente. Tarefa continua active.
Relatorio funcional: secao22 de reports/03-sistemas-operacionais/relatorio-correcao-arquitetura.md.

## Ordem de carga e debriefing (pedido2026-11-03)

Usuario pede primeiro a mudanca carga-na-frente e depois explicacao conceitual,
com diagramas gerais,objetivos/decisoes e antes/depois do primeiro checkpoint.
Detalhes de codigo somente quando pedir a proxima parte. Documento criado:
reports/03-sistemas-operacionais/02-evolucao-cminus/documentacao/01-visao-geral.md. Sem commit/push.
Replay modelo: primeiroPID1,14quantums da carga,exits2,3,4,5,6,7,9,10,8,1.
Isso observa exit real,noinput; nao confundir OUTPUT com termino ou um caso
com espera de teclado com prova isolada de preempcao. Ensaiofisico da nova
ordem ainda pendente. Guia atualizado send2/3/4/5/7/9(48,18).

Ordemcargaprimeiro: RTLauto569/interativo884 PASS,60testes74.165s e fit/timingPASS.
Comparadas imagens finais a ambas simulacoes e60hashes atuais. Nenhum upload.

## Inventario de rastreabilidade solicitado em2026-11-03

Usuario pediu CSV com partes alteradas/incluidas/criadas, relevancia,trechos,
origem,caminhos/linhas,motivos,conexoes e separacao entre modulo e ferramenta.
Inventario em reports/03-sistemas-operacionais/02-evolucao-cminus/documentacao/02-inventario-codigo-so.csv;
metodologia no LEIA-ME ao lado. Compara HEAD7211b11,checkpoint cooperativo e
fontes atuais; autoria/data individual nao inferidas do worktree misto.
Inclui as fontes canônicas reutilizadas; o CSV é uma captura histórica, não memória operacional.
Nao altera codigo do SO nem repete ensaios fisicos. Ferramentas/caches/terceiros
foram excluidos e reference/ nao foi explorada. Roteiro de verificacao compara
citacoes,hashes,cobertura,ordenacao e integridade do CSV final.

## Guia completo de comandos e roteiro de artigo (2026-11-03)

Criado operating_system/preempt/COMMANDS.md com os18 comandos reais, formas
run all/auto/individual,20 nomes,send assinado,editor .w/.q/.c,confirmacao12345,
limites,numerosPID/comando/token,erros e diferencas do baseline/menu numerico.
Distingue mem(metadata64) e regs(ctx0salvo) de inspecao arbitraria; fork/yield
sao funcoes C-minus,nao comandos do terminal. README preempt e raizOS ligam o guia.
Criado reports/03-sistemas-operacionais/02-evolucao-cminus/documentacao/03-roteiro-artigo.md com20 secoes,
casos didaticos,figuras e matriz de evidencias. E proposta de artigo,nao novas
funcionalidades. Verificacao documental:18nomes decodificados do dispatcher,
20programas,3controleseditor,9ancoras de fonte e32links locais PASS.
Nenhuma alteracao no codigo de execucao,nenhum upload ou ensaiofisico nesta entrega.
O CSVanterior continua captura de antes desses novos documentos.


## Melhoria futura: espaço virtual do usuário começando em zero

Pedido em2026-11-04: permitir usar o endereço virtual0, removendo o deslocamento inicial64 do perfil preemptivo. Somente registrar; não implementar nem modificar a entrega funcional agora.

- Situação atual: dados/literais virtuais64..127, pilha128..159; tradução física slotBase+(addr-64).
- Proposta a investigar: dados/literais0..63, pilha64..95 e tradução slotBase+addr, mantendo96palavras físicas por processo. Isso simplifica o mapa; não representa liberar64palavras físicas por processo.
- Alteração coordenada: geração de endereços e literais do compilador/assembler no perfil, builders do kernel e programas quando aplicável, dados iniciais, SP/FP, checagens e tradução no RTL, modelos e documentação. Preservar os perfis anteriores.
- Conferir ponteiros, chamadas/pilha, limites, isolamento e fork; regenerar catálogo e imagens correspondentes e validar software/RTL/Quartus antes de qualquer atualização física.
- Próximo passo, quando autorizado: delimitar uma mudança exclusiva do mapa do usuário preemptivo, com checkpoint e revisão das dependências do valor64; não substituir esse número globalmente.


## Perguntas ao professor: BIOS e armazenamento

Registro solicitado em 2026-11-04. Perguntar se cada ponto é uma exigência da entrega ou pode permanecer como melhoria futura:

1. BIOS: o kernel já gravado na ROM da FPGA atende ao requisito, ou é obrigatório que uma BIOS carregue o próprio kernel do armazenamento?
2. Programas e arquivos no mesmo lugar: é aceita a separação atual entre programas no catálogo da flash do Arduino e arquivos na EEPROM, ou ambos precisam estar no mesmo sistema de arquivos?

Somente consulta ao professor; nenhuma implementação autorizada por este registro.
