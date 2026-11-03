# Usar a shell executada em C-minus na FPGA

O SO em C-minus interpreta os comandos e gerencia processos, memoria e arquivos.
O Arduino captura linhas, mostra os bytes solicitados pela FPGA e atende
leituras/gravacoes de blocos EEPROM. O PC serve apenas de terminal. O modelo
Python e bancada de testes, nao participa do sistema nas placas.

## 1. Selecionar a imagem certa

As duas interfaces sao explicitas e compartilham kernel e escalonador:

| Interface | Build | Projeto Quartus | Imagem |
|---|---|---|---|
| Shell textual nova | --console shell | SoftwareOS_Shell_EP4CE10.qpf | software_os_shell_ep4ce10_output/SoftwareOS_Shell_EP4CE10.sof |
| Demo numerica anterior | padrao, sem --console | SoftwareOS_EP4CE10.qpf | software_os_ep4ce10_output/SoftwareOS_EP4CE10.sof |

Todos esses projetos ficam em `processor/Processor_home_testing/`. Dispositivo
fisico: EP4CE10E22C8. `SoftwareOS.qpf` e o baseline EP4CE6 com portas virtuais;
nao usar na placa fotografada. Nao usar MicroOS nem o projeto DE2-115.

A shell precisa do firmware atualizado
[software_os_io.ino](../io_module/software_os_io/software_os_io.ino).
Se o firmware antigo responder ao teste de versao, a tarefa retorna OUTPUT
numerico-95 e termina antes de enviar texto. Atualizar as duas pontas.

## 2. Compilar pelo WSL

No Ubuntu/WSL:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler
python3 -B -m operating_system.target.build operating_system/target/kernel.cm --console shell
python3 -B -m unittest discover -s operating_system/target -v
```

Produtos: `operating_system/target/build-shell/rom.mif`, `ram.mif`, HEXs e
manifesto. O builder junta `kernel.cm`, `shell.cm` e `scheduler.cm`, nesta ordem.
O menu anterior usa `kernel.cm`, `demo.cm`, `scheduler.cm`, gerando `target/build/`.
Nao copiar MIFs da shell para a ROM4096 da demo. A shell usa ROM8192 e a mesma
RAM2048; ISA, pinagem e escalonamento cooperativo permanecem os mesmos.

Para repetir o teste RTL com ModelSim instalado no Windows deste PC:

```bash
/mnt/c/Python314/python.exe -B tools/run_software_os_shell.py
```

Para gerar o SOF da shell:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler/processor/Processor_home_testing
/mnt/d/intelFPGA/20.1/quartus/bin64/quartus_sh.exe --flow compile SoftwareOS_Shell_EP4CE10
```

## 3. Carregar Arduino e FPGA

1. Fechar o Monitor Serial. Reabrir o sketch atualizado pelo caminho acima
   na IDE Arduino, selecionar Arduino Uno e sua porta USB real e clicar Carregar.
   COM9 foi confirmada anteriormente; conferir a porta na sessao atual.
2. No Quartus, abrir `SoftwareOS_Shell_EP4CE10.qpf`. Em Programmer, selecionar
   USB-Blaster e o SOF da shell da tabela, marcar Program/Configure e usar Start.
3. Manter RESET da FPGA pressionado durante a abertura do Monitor Serial.
   Selecionar115200 e Nova linha, aguardar inicializacao do UNO e soltar RESET.
4. Esperar o banner `microOS C- shell v2`, o resultado da montagem e o prompt
   `/$ `. As tarefas0/1 tambem mostram seus oito OUTPUTs numericos finitos.
   Nao ha STATUS periodico. BOOT sozinho confirma somente o Arduino.

O procedimento acima e uma instrucao para a bancada; o agente nao fez upload
nem programou as placas. A imagem SOF e volatil e deve ser recarregada apos
desligar a FPGA. O firmware do UNO permanece gravado.

Fiacao, alimentacao e conversao de nivel continuam em [HARDWARE.md](HARDWARE.md).
Nao mudar fios para esta interface. Nao ligar GPIO5V diretamente na FPGA.

## 4. Primeira sessao: preservar o arquivo ja testado

O usuario comprovou recuperacao de65 apos reinicio e escrita de66 no arquivo
`demo`. **Nao formatar esse volume para iniciar a shell.** No prompt, enviar
uma linha por vez, esperando a resposta e o novo prompt:

```text
ls
cat demo
ps
pwd
```

Se o volume ainda contiver a ultima gravacao informada, `ls` mostrara `demo 1`
e `cat demo` mostrara `B`, seguido de `ok`. O PC nao le esse arquivo localmente:
a FPGA consulta sua API de arquivos e recebe os blocos do Arduino.

| Comando | Funcao e limite |
|---|---|
| help | Lista os comandos disponiveis |
| ls | Lista nomes e tamanhos na raiz |
| cat nome | Le arquivo e mostra bytes, seguido de uma nova linha |
| nano nome | Editor simples por linhas; ver abaixo |
| rm nome | Remove arquivo; nao apaga com seguranca o conteudo antigo |
| cp origem destino | Copia; se destino existe, pede12345 antes de sobrescrever |
| mv origem destino | Renomeia; destino existente retorna erro-17 |
| pwd | Mostra / |
| cd /, cd ., cd .. | Permanecem na raiz unica; outros diretorios retornam-95 |
| ps | Mostra PID e estado:1READY,2RUNNING,3BLOCKED,4TERMINATED |
| mem INDEX COUNT | Mostra palavras do buffer de metadados, INDEX0..63, COUNT1..16, sem ultrapassar63 |
| regs | Mostra contexto salvo doPID0: indices0..31 registradores,32PC,33link,34flags |
| mount | Tenta remontar o volume existente, sem apagar |
| format | Apaga volume somente apos confirmacao exata12345 |
| exit | Encerra tarefa da shell; reset coordenado inicia outra sessao |

Os comandos e seus argumentos sao interpretados pelo C-minus. Nomes tem1..7
caracteres sem espacos, barra ou contrabarra. Use comandos minusculos; nao ha
aspas, pipes, expansao de variaveis ou caminhos de diretorios. `mem` inspeciona
somente o buffer RAM de metadados; nao e leitura de endereco absoluto nem
garantia de que o volume esta montado. `regs` nao mostra registradores vivos.

## 5. Editar e copiar um arquivo

Enviar cada linha separadamente, aguardando `/$ ` ou `> `:

```text
nano teste
.c
ola
.w
cat teste
cp teste copia
ls
```

O editor carrega o arquivo existente, se houver; novas linhas sao acrescentadas
ao buffer com LF. `.c` limpa o buffer, `.w` salva e sai, `.q` sai descartando
edicoes. Cancelar um arquivo novo nao o cria. Falha ao salvar conserva o buffer
e deixa o editor aberto. Arquivo tem ate64bytes; cada linha tem ate63 caracteres
ASCII e o LF ocupa um byte adicional. Os comandos especiais do editor ocupam
linhas inteiras; nao sao inseridos como conteudo literal.

Esse editor nao e GNU nano, nao usa Ctrl+O/Ctrl+X nem controle de tela ANSI.
A implementacao inteira da edicao e salvamento esta em C-minus. Linhas fora
do limite sao rejeitadas sem gravar a versao parcial no arquivo.

## 6. Continuar a prova de persistencia

1. Concluir uma gravacao de `teste` e esperar voltar a `/$ `.
2. Reiniciar as duas pontas coordenadamente e executar `cat teste`, sem formatar.
3. Para testar perda total de alimentacao, desligar ambas as placas seguindo
   a sequencia eletrica do guia. Religar, reprogramar somente o SOF correto,
   reiniciar a sessao coordenadamente e executar `ls` e `cat teste` novamente.
4. Guardar o texto recebido antes/depois. O agente nao executa esse ensaio
   fisico nem o considera aprovado sem evidencia do usuario.

O usuario ja forneceu trace de help/ls/cat demo/ps e depois edicao, gravacao,
leitura e copia de ola (teste4/copia4) na shell fisica. A persistencia desses
novos arquivos apos reinicio/desligamento continua pendente.
Se preferir concluir primeiro a demo numerica, seu roteiro de
reinicio/desligamento esta em [USAGE.md](USAGE.md#7-verificar-persistencia-fisica).

## 7. Erros e limites

`err -2`: arquivo inexistente; `-5`:E/S ou volume indisponivel; `-16`:recurso
ocupado; `-17`:destino existente; `-22`:entrada/argumento/confirmacao invalida;
`-28`:volume ou buffer cheio; `-38`:comando desconhecido; `-95`:nao suportado.
Se a montagem inicial falhar, tentar `mount` e diagnosticar o enlace antes de
considerar `format`. Nao ha formatacao automatica.

Continuam3tarefas estaticas,4arquivos de64bytes, sem preempcao, MMU, loader ou
execucao de arquivos. Nao existe isolamento de programas arbitrarios. Uma E/S
aceita e sem resposta pode deixar a tarefa bloqueada; nao ha timeout de resposta.
Commits de blocos sao protegidos pelo controlador EEPROM, mas a atualizacao
dados+metadados do filesystem nao e uma transacao multibloco com journal.

Contrato de texto, propriedade dos buffers e criterios de teste:
[SHELL_CONTRACT.md](SHELL_CONTRACT.md). Evidencias reais: [VALIDATION.md](VALIDATION.md).
