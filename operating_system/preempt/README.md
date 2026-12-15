# microOS preemptivo em C-minus: dez programas no UNO

Esta revisao oferece dez programas interativos e dez versoes automaticas,
selecionaveis a cada execucao, com ate dez processos usuarios simultaneos.
Ela preserva o processador original e acrescenta mecanismos de
interrupcao, contexto e carga de instrucoes. O kernel, a shell, o carregador,
o escalonador e a politica de arquivos executam em **C-minus na FPGA**.
O Arduino fornece texto, blocos EEPROM e imagens compiladas em sua flash.
O PC compila/programa antes do ensaio e depois funciona somente como terminal.

Referencia completa de sintaxe,variacoes,editor e erros:
[guia dos18 comandos](COMMANDS.md). Para estruturar uma explicacao completa,
consultar o [roteiro de artigo](../../reports/03-sistemas-operacionais/02-evolucao-cminus/documentacao/03-roteiro-artigo.md).

Os testes de software, RTL e compilacao fisica estao em [VALIDATION.md](VALIDATION.md).
O usuario forneceu o [primeiro lote fisico interativo](../../reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/2026-11-02-preemptiva-fisica-primeiro-lote.md):
as16 saidas esperadas chegaram; falta ps final para todos os terminos.
A atualizacao com versoes automaticas ainda precisa de ensaio nas placas.
O perfil cooperativo anterior
continua em [target/](../target/README.md), sem trocar suas fontes ou firmware.

## Versao salva para retorno

Checkpoint anterior a estas alteracoes:
`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_205147_shell-cooperativa-validada/`.
Contem `workspace.zip`, `manifest.json` e `README.md` com restauracao.
Inclui as mudancas locais, fontes, Git, ferramentas e imagens existentes:
9685 arquivos, ZIP de 436858818 bytes, entradas verificadas por SHA256.
Nao captura a EEPROM fisica nem o estado vivo da FPGA. A pasta `reference/`
e locks temporarios Quartus ficaram fora. Restaurar em outra pasta vazia.

O primeiro lote preemptivo interativo tambem foi preservado antes desta
atualizacao, em checkpoint **parcial** de fontes/catalogo/MIF/SOF:
`D:/LocalVSCodes/cminus_compiler/.local/checkpoints/cminus_compiler/2026-11-02_preemptivo-primeiro-lote-fontes-imagem/`.
Seus40 hashes foram verificados; nao inclui Git/workspace completo ou EEPROM.

## Arquivos a carregar

| Componente | Perfil novo preemptivo | Perfil anterior cooperativo |
|---|---|---|
| Arduino IDE, sketch | `operating_system/io_module/preempt_os_io/preempt_os_io.ino` | `operating_system/io_module/software_os_io/software_os_io.ino` |
| Projeto Quartus | `processor/Processor_home_testing/PreemptOS_EP4CE10.qpf` | `processor/Processor_home_testing/SoftwareOS_Shell_EP4CE10.qpf` |
| Imagem FPGA | `processor/Processor_home_testing/preempt_os_ep4ce10_output/PreemptOS_EP4CE10.sof` | `versoes/02-so-cooperativo-cminus/02-shell-textual/SoftwareOS_Shell_EP4CE10.sof` |

Usar o par completo da mesma coluna. A versao de console nova e 3; a shell
cooperativa usa 2. O chip fotografado e **EP4CE10E22C8N**; projetos EP4CE6
e DE2-115 nao servem para programar esta placa.

## Primeiro teste fisico, passo a passo

1. Manter a montagem ja conferida: D10 -> conversao -> P1 **11**;
   D11 -> conversao -> P1 **7**; D13 -> conversao -> P1 **2**;
   P1 **3** -> retorno MISO -> D12; GND comum. Sao os numeros impressos
   junto aos contatos, nao a contagem de furos. Alimentacao, divisores e
   limites eletricos continuam no [HARDWARE.md](../target/HARDWARE.md).
   Este perfil nao exige mudar os fios. O retorno direto experimental
   nao ganha garantia eletrica por causa desta atualizacao.
2. Fechar o Monitor Serial. Na Arduino IDE abrir o **novo** sketch indicado
   acima; `catalog.h` precisa estar na mesma pasta. Selecionar Uno e a porta
   que aparece ao conectar o UNO (COM9 foi a porta no ensaio anterior;
   conferir, pois ela pode mudar). Carregar e aguardar a verificacao concluir.
   O upload normal nao solicita formatacao da EEPROM.
3. No Quartus abrir `PreemptOS_EP4CE10.qpf`. Em Tools > Programmer selecionar
   USB-Blaster, JTAG, adicionar somente o **novo SOF** da tabela, marcar
   Program/Configure e clicar Start. Se ja existir uma linha apontando para
   outro SOF, remove-la antes de adicionar esta imagem. Nao usar o SOF da
   pasta `preempt_fit_verified`: foi uma tentativa com timing reprovado.
4. Abrir Monitor Serial a **115200**, com terminacao **Nova linha**. Pressionar
   RESET da FPGA para reiniciar o kernel com o novo firmware ja ativo.
   A abertura do monitor pode reiniciar o UNO; esse reset nao reinicia a FPGA.
   Evitar reiniciar somente o UNO no meio de uma operacao. Para recomecar,
   reiniciar o UNO e depois a FPGA. O esperado e `microOS C- preempt v3`
   e, se o volume anterior montar, mensagem de sucesso e prompt `/$ `.
5. Executar `help`, `ls` e `cat demo`. Confirmar que os arquivos anteriores
   permanecem. **Nao executar format para testar a atualizacao.** Se aparecer
   erro de montagem, guardar o erro e diagnosticar antes de apagar o volume.
6. Executar `progs`: devem aparecer os vinte nomes, os dez da tabela abaixo
   e as versoes com prefixo a, seguidos de seus tamanhos em instrucoes.
   Para o teste interativo, executar `run all` **uma vez**.
   Esperar voltar o prompt antes de enviar outro comando.
7. Executar `ps`. Depois de um reinicio limpo, os programas recebem PID1..10
   na ordem da tabela. Fornecer os numeros abaixo com `send PID VALOR`.
   Antes de cada entrada conferir que aquele PID esta `aguardando E/S`.
   Enquanto um PID espera entrada, os outros podem calcular e terminar.
8. No caso do MDC, enviar `send 9 48`, esperar a nova espera de entrada do
   PID9, e so entao enviar `send 9 18`. Enviar antecipadamente retorna erro
   -22: aguardar o PID pedir entrada e repetir o comando completo.
9. Ao final, `ps` deve mostrar os dez processos encerrados com sucesso.
   Guardar a transcricao desde o BOOT, os comandos enviados e as saidas
   numericas por PID. Isso sera a evidencia fisica desta revisao.

A CPU deste perfil esta no clock conservador de10kHz. O carregador e a
formatacao de texto fazem muitas instrucoes C-minus: aguardar o prompt,
sem presumir resposta instantanea. A latencia real deste conjunto ainda
sera medida na bancada; nao reiniciar uma placa enquanto aguarda gravacao.

| PID em boot limpo | Programa | Entrada pela shell | Saida numerica esperada |
|---|---|---|---|
| 1 | carga | nenhuma | 4992 |
| 2 | soma | `send 2 10` | 55 |
| 3 | fat | `send 3 5` | 120 |
| 4 | fib | `send 4 10` | 55 |
| 5 | primo | `send 5 29` | 1 |
| 6 | maior | nenhuma | 25 |
| 7 | busca | `send 7 15` | 4 |
| 8 | bubble | nenhuma | 1, 2, 3, 7, 8, 9 |
| 9 | mdc | `send 9 48`, depois `send 9 18` | 6 |
| 10 | matriz | nenhuma | 100, 30 |

`ps` informa bloqueio de E/S tanto para entrada quanto para saida; um `send`
recusado durante uma saida nao entrega o valor a outro processo. Nao colar
varios comandos de uma vez: o terminal captura uma linha por pedido.

## Escolher a versao sem entradas do usuario

Depois de carregar o **Arduino e o SOF atualizados**, executar:

```text
run auto
```

Os dez processos fazem os mesmos calculos com os valores de entrada da
tabela ja atribuidos em suas fontes C-minus. Nao e necessario enviar nenhum
`send`. Aguarde as16 saidas numericas e consulte `ps` para confirmar os
dez encerramentos. Para visualizar as saidas com menos interrupcoes,
aguarde o lote avancar antes de consultar ps.

Os processos recebem os slots disponiveis; em boot limpo sao PID1..10 na
mesma ordem da tabela. A escolha e feita a cada inicio:

Desde2026-11-03 os dois lotes iniciam carga/acarga primeiro: PID1 recebe a
primeira vez, mas nao tem prioridade permanente. O catalogo mostrado por
progs mantem a ordem antiga; catalogo nao e a fila de execucao. Para observar
preempcao sem a interferencia de espera por teclado, usar run auto. A
simulacao verifica que PID1 executa primeiro, sofre interrupcoes de quantum
e outro PID executa exit antes dele. OUTPUT nao equivale ao evento exit.
Esta mudanca da ordem exige atualizar somente o SOF; o sketch/catalogo
anterior de20 imagens nao mudou. A versao automatica completa inicialmente
ainda exige o sketch novo se a placa tiver firmware de apenas10 imagens.

| O que executar | Com entrada do usuario | Sem entrada do usuario |
|---|---|---|
| Lote dos dez | `run all` | `run auto` |
| Soma | `run soma` | `run asoma` |
| Fatorial | `run fat` | `run afat` |
| Fibonacci | `run fib` | `run afib` |
| Primo | `run primo` | `run aprimo` |
| Maior | `run maior` | `run amaior` |
| Busca | `run busca` | `run abusca` |
| Bubble sort | `run bubble` | `run abubble` |
| MDC | `run mdc` | `run amdc` |
| Matriz | `run matriz` | `run amatriz` |
| Carga | `run carga` | `run acarga` |

Maior, bubble, matriz e carga ja nao pediam entrada nas fontes originais;
suas copias automaticas permanecem equivalentes. As demais substituem
input() por atribuicoes C-minus dos valores10,5,10,29,15,48 e18 conforme
o programa. As fontes extras sao editaveis em `programs_auto/`; os originais
em compiler/docs/input/cminus/ permanecem intactos.

E possivel misturar versoes individuais ate o limite de dez processos.
`run auto` e `run all` exigem dez slots livres; aguarde todos terminarem
antes de iniciar outro lote. Slots encerrados sao reutilizados, sem precisar
reiniciar ou atualizar o firmware para trocar de versao. O comando escolhe
novos processos; nao modifica processos que ja estejam executando.

As20 imagens ficam na flash; blocos identicos sao compartilhados somente
para economizar flash. Cada processo recebe sua propria copia de dados na
FPGA. O Arduino continua sem fornecer inputs ficticios ou interpretar comandos.

## Comandos e apresentacao

`run soma` inicia apenas esse programa. `run all` prepara dez contextos antes
de liberar o lote; exige dez slots livres. `progs` consulta o catalogo.
`send PID VALOR` e interpretado pelo SO e fornece um inteiro de 32 bits a
um processo bloqueado em `input()`. O Arduino nao decide o destino.

O texto digitado fica junto ao prompt e ha uma quebra de linha antes da
resposta. O Monitor Serial da IDE envia a linha somente ao pressionar Enter;
o eco aparece nessa hora. Em terminal com eco local, desativar o eco local
para nao duplicar caracteres (`ECHO_TEXT` no sketch controla o eco do UNO).
Saidas concorrentes continuam identificadas por `OUTPUT pid=... value=...`;
o prompt nao tem redesenho de terminal ANSI, portanto uma saida pode surgir
enquanto voce esta digitando. Tambem pode entrar entre os chunks de32 bytes
de uma resposta longa da shell, quebrando uma palavra. Esse defeito de
apresentacao foi observado no primeiro ensaio e ainda nao esta corrigido;
nao confundir com valor numerico errado nem com erro de execucao da CPU.

Exemplos de mensagens do SO:

```text
/$ ps
$> PID 0: executando
$> PID 3, pai 0: aguardando E/S
$> PID 4, pai 0: encerrado com sucesso
$> PID 0: comando 7 concluido com sucesso
/$
```

`ps` consulta o estado; a mensagem de encerramento acima nao e uma notificacao
assincrona automatica. `comando 7` identifica a operacao da shell PID0,
nao o token SPI nem o termino de todos os programas iniciados por `run`.
Um filho criado por `fork()` mostra o PID do processo pai.

Os comandos anteriores continuam: `ls`, `cat`, `cp`, `mv`, `rm`, `nano`,
`pwd`, `cd`, `mount`, `format`, `mem`, `regs`, `exit`.
O sistema tem somente o diretorio raiz: `cd /`, `cd .` e `cd ..` sao aceitos,
sem criar uma hierarquia Linux. `nano NOME` e um editor de linhas simples:
mostra `Editando: NOME`, conteudo atual e prompt `NOME> `;
`.c` limpa o buffer, `.w` grava, `.q` cancela. Linhas normais sao acrescentadas.
`mem INICIO QUANTIDADE` inspeciona somente o buffer de metadados (64 palavras,
ate16 por comando); `regs` mostra o contexto salvo da shell, nao registradores
arbitrarios de outro PID. Nao e o nano completo do Linux.

## Compilar novamente pelo WSL

Na raiz do repositorio dentro do WSL:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler
python3 -B -m operating_system.preempt.programs
python3 -B -m operating_system.preempt.build
python3 -B -m unittest discover -s operating_system/preempt -q
```

O primeiro comando gera `catalog.h` e `manifest.json` junto ao novo sketch;
o segundo gera `operating_system/preempt/build/rom.mif` e `ram.mif`.
Depois de mudar os programas, carregar novamente o UNO. Depois de mudar o
kernel/MIF/RTL, executar Processing > Start Compilation no projeto Quartus
novo e programar seu SOF atualizado. Nao editar `catalog.h` ou MIF manualmente.
O compilador usa Flex/Bison/GCC/make do WSL ja utilizados neste projeto.

As simulacoes usam o ModelSim Windows instalado no computador. Pelo WSL,
chamar o Python Windows, a partir da mesma raiz:

```bash
python.exe -B tools/run_preempt_os_rtl.py
python.exe -B tools/run_preempt_kernel.py
python.exe -B tools/run_preempt_kernel.py --auto
```

O segundo teste pode levar varios minutos. Ele compara as imagens compiladas
no modelo e no RTL; nenhum destes comandos programa uma placa.

## Limites desta entrega

- Dez usuarios + shell PID0; PID11 e apenas endpoint interno do carregador.
  PIDs encerrados podem ser reutilizados. Nao ha `wait`, sinais, pipes ou exec POSIX.
- Cada programa tem ate512 instrucoes,64 palavras estaticas e32 de pilha;
  inteiros/palavras tem32 bits. Os dez atuais usaram ate20 estaticas e14 de pilha.
  Recursao/codigo maior pode ultrapassar os limites. O compilador verifica
  tamanho de codigo e estaticos; nao prova estaticamente o limite de pilha.
- A traducao de memoria restringe usuarios ao proprio slot de96 palavras.
  Nao separa a pilha dos globais dentro desse slot: um estouro ainda pode
  corromper os dados do proprio processo antes de atingir o limite externo.
  O cache executavel limita PC a512 posicoes, nao prova a seguranca de todo
  programa arbitrario. Instrucoes privilegiadas, PC fora da area de usuario,
  acessos externos ao slot e divisao por zero geram falha tratada.
- A FPGA tem um cache de codigo compartilhado de512 palavras. Trocar entre
  imagens diferentes recarrega codigo do UNO; os dez dados/contextos permanecem
  residentes. E concorrencia numa CPU unica, sem dez nucleos nem dez ROMs.
- O quantum e1000 fronteiras seguras de instrucoes de usuario; independe de
  yield. Kernel e shell privilegiada nao sao preemptados. Uma DIV termina antes
  da interrupcao. Nao ha garantia de tempo real; carga, kernel e SPI somam latencia.
- Kernel8192/8192 instrucoes, estaticos1489/1536;46/46 M9K usados. Nao ha
  folga de instrucoes na ROM desta imagem. Ha pouquissima
  folga. Ampliar indiscriminadamente mensagens, tabelas ou pilhas quebra o fit.
- O catalogo e somente leitura e separado da EEPROM: criar um arquivo com
  `nano` nao o torna executavel. Compilar novas fontes no PC e atualizar o
  catalogo e uma etapa offline; o UNO nao interpreta C-minus.
- O volume anterior permanece com4 arquivos, nomes1..7 caracteres, ate64 bytes
  por arquivo. Os programas do catalogo usam E/S escalar; operacoes de arquivos
  seguem pela shell, sem API de arquivos por processo usuario nesta revisao.
- `fork()` existe como funcao C-minus sobre uma syscall: copia contexto e96
  palavras, retorna PID filho no pai e0 no filho. Nao e requisito para `run all`.
  O teste de fork usa uma fonte especifica em bancada de simulacao; nenhum dos
  dez programas canonicos chama fork automaticamente.

Na primeira entrega dois agentes trabalharam em compilador/catalogo/firmware
e mecanismos RTL; a integracao e revisao final ficaram com o orquestrador,
sem parecer independente concluido naquela entrega. Nesta atualizacao um
agente entregou o catalogo automatico e revisou em leitura os arquivos do
integrador. Duas lacunas de validacao foram corrigidas e ganharam testes;
a revisao nao cobriu toda a base. Lista de mudancas por funcao:
[relatorio](../../reports/03-sistemas-operacionais/02-evolucao-cminus/relatorio-correcao-arquitetura.md).
