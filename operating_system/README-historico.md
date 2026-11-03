# Historico: documento anterior

> Arquivo historico preservado durante a revisao documental de 2026-10-16.
> O texto abaixo e um retrato anterior, incluindo instrucoes, links e resultados
> da epoca; nao e guia de uso ou montagem atual. Consulte a
> [entrada atual](README.md) para o perfil SoftwareOS, kernel C-minus e modulo UNO.
> Nao usar este historico para escolher firmware, ligacoes ou SOF.

---

# microOS cooperativo

> Arquitetura anterior, rejeitada para a disciplina em 2026-10-14: o
> escalonador RTL e o provider de arquivos no PC descritos abaixo nao atendem
> ao requisito de SO em C-minus na FPGA. A implementacao corrigida e seu
> estado de validacao ficam em [target/README.md](target/README.md).

Perfil opt-in de execucao para o processador home e ferramentas de bancada.
O escalonador fica no nucleo RTL; o modelo Python reproduz suas interfaces.
O UNO R3 faz a ponte USB/SPI. Nesta entrega o PC oferece console e arquivos
em uma imagem persistente MicroFS. Nao exige cartao SD nem interpreta arquivos
de dados como executaveis.

## Comecar no PC

No Windows, abrir a distribuicao Ubuntu pelo menu Iniciar. No terminal WSL,
entrar na raiz do repositorio:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler
```

O ambiente requer Python 3.10+ e GCC/Flex/Bison/make. Para instalar as
dependencias no Ubuntu do WSL:

```bash
sudo apt update
sudo apt install -y python3 python3-serial gcc flex bison make
```

Ja dentro da raiz do repositorio, construir, verificar e abrir o console com:

```bash
python3 -B -m operating_system.build
python3 -B -m operating_system.verify --report operating_system/build/acceptance.json
python3 -B -m operating_system.console
```

O builder compila os quatro exemplos C-minus e gera `manifest.json`,
`rom.hex/mif`, `ram.hex/mif` e assembly individual em `operating_system/build/`.
Artefatos desse diretorio sao gerados; alterar fontes, nao imagens manualmente.
O comando verify usa disco temporario, sem formatar a imagem do console.

Para repetir o roteiro do terminal:

```bash
python3 -B -m operating_system.console --script operating_system/programs/console-demo.txt
```

| Comando | Operacao |
|---|---|
| `ps` | Estados, PC local e codigo de termino |
| `run PID` | Reiniciar programa estatico terminado |
| `send PID NUMERO` | Entrada inteira para input() |
| `text PID TEXTO` | Bytes ASCII para os_read(0, ...) |
| `regs PID` | Registradores, PC, link e flags |
| `mem PID ENDERECO QUANTIDADE` | Ler palavras locais |
| `poke PID ENDERECO PALAVRAS...` | Escrever tarefa bloqueada/inativa |
| `ls`, `cat NOME`, `write NOME TEXTO` | Listar, ler e gravar arquivos |
| `rm NOME`, `mv ANTIGO NOVO` | Remover e renomear arquivos fechados |
| `fsck`, `mount`, `format` | Verificar, remontar ou apagar explicitamente o volume |
| `wait SEGUNDOS`, `quit` | Aguardar saidas ou fechar o terminal |

Nao ha troca forcada de processo por tempo. Uma tarefa que nao chama yield,
nao bloqueia e nao termina pode monopolizar a CPU. O limite de instrucoes do
verificador serve somente para detectar um ensaio que nao termina.

## Programas e servicos

Os programas sao imagens estaticas, ate quatro, com 4096 palavras totais de
codigo e 224 palavras de RAM por tarefa. A pilha descendente ocupa 0..63;
globais e literais ocupam 64..223. Enderecos de dados/PC sao locais por tarefa.
Boot/reinicio carregam globais e literais na RAM a partir da imagem de dados.

```bash
python3 -B -m operating_system.build meu_programa.cm outro_programa.cm
```

Alterar os programas exige nova imagem de ROM e nova compilacao FPGA.
`run` reinicia somente uma imagem ja instalada. As chamadas adicionais sao
`yield()`, `exit(code)`, `getpid()` e `os_open/os_read/os_write/os_close/
os_remove/os_rename`; `input/output` tambem viram servicos cooperativos.
O front-end habilita esses builtins com `CMINUS_MICROOS=1`, definido pelo builder.
O back-end usa `generate_assembly(..., microos=True)`; o perfil antigo permanece
separado. A instrucao SYS utiliza Type=10, indisponivel no processador legado.

Buffers C-minus sao vetores de inteiros com um byte por palavra; nomes usam
ate 16 bytes ASCII e zero final. Retornos negativos sao errno; duas vagas de
arquivo por tarefa (fd 2/3), fd 0/1 para console. O backend MicroFS aceita nomes
de ate 31 bytes, mas chamadas de tarefas seguem o limite menor do protocolo.
Arquivos abertos por escrita possuem acesso exclusivo no provider.

## Arduino e FPGA

Firmware da ponte: `io_module/microos_bridge/microos_bridge.ino`.
O sketch antigo `io_module.ino` permanece para ensaios da entrada manual.
**Os dois sketches usam protocolos diferentes.** O Monitor Serial textual
nao controla a ponte binaria; usar o terminal Python.

```bash
ls /dev/ttyACM* /dev/ttyUSB* /dev/ttyS* 2>/dev/null
python3 -B -m operating_system.console --port /dev/ttyACM0
```

Trocar `/dev/ttyACM0` pela porta encontrada no primeiro comando. Em instalacoes
nas quais as portas COM sao expostas diretamente, `COM5` corresponde a
`/dev/ttyS4`. A placa FPGA deve conter a mesma imagem do manifesto.
UNO: CS D10, MOSI D11, MISO D12, SCK D13; modo0, 125 kHz, USB115200.
Sinais UNO->FPGA exigem conversao de 5 V para 3,3 V. O retorno deve ter nivel
compativel com a entrada UNO. GND comum; alimentacoes independentes documentadas.
Nao reutilizar KEY[0..3] como SPI nem inferir slots de header de pinos do chip.

O projeto microOS e separado do projeto legacy `Processor`. A pinagem fisica
SPI e um requisito de montagem ainda dependente do esquema/revisao da RZ301.
Resultados Quartus com portas virtuais servem para fit/timing, nao autorizam
programar uma montagem fisica. O guia final distingue esses resultados dos
ensaios fisicos e registra os comandos RTL/Quartus efetivamente validados.

Na placa, boot deixa tarefas UNUSED: iniciar com `run 0`..`run 3` no terminal.
O modo Python inicia automaticamente os programas do manifesto. Guia final:
[montagem e diagnostico](../reports/sistema-operacional/planejamento/guia-hardware.md).

## Verificacao

```bash
python3 -B -m unittest discover -s operating_system/tests -v
python3 -B compiler/codegen/assembler_regressions.py
make -C compiler test_analysis
python3 -B tools/run_microos_rtl.py --fit
python3 -B tools/run_microos_spi_tests.py
```

Os testes exercitam compilacao C-minus, dados/literais, contextos, bloqueio,
limites, descritores, CRC, retries e falhas de persistencia. ModelSim/Quartus e
ensaios na placa produzem evidencias separadas; nao inferir um a partir do outro.
O teste E2E SPI executa as quatro demos via EVENT/COMPLETE com um provider
deterministico de bench. Persistencia do provider real e verificada em Python.

## Limites

- MicroFS v1 grava snapshots completos em arquivo com checksum; nao e FAT nem
  backend SD. Recuperacao de falha de I/O exige remontagem; fsck nao repara
  bytes danificados nem formata automaticamente. Garantias de falta de energia
  dependem do sistema de arquivos do PC; nao ha multiplos writers concorrentes.
- I/O espera o provider conectado. O provider usa timeout de 30 segundos para
  entrada; reset/desconexao exigem restabelecer uma sessao conhecida.
- Sequencias/tokens de 8 bits nao oferecem protecao permanente contra replay
  apos wrap. Uma sessao antiga deve ser drenada antes de reset/reinicio.
- Leitura de diagnostico de tarefas ativas e uma observacao em movimento;
  multiplos comandos nao formam um snapshot atomico. Escrita e restrita a
  tarefas inativas/bloqueadas. Uma transferencia longa com erro pode deixar
  parte do buffer atualizada; o retorno continua indicando falha.
- Sem modo privilegiado, MMU, preempcao, carregamento dinamico ou isolamento
  forte. Enderecos e instrucoes sao verificados pelo perfil microOS.

Contrato detalhado: [CONTRACT.md](CONTRACT.md).
Resultados executados: [VALIDATION.md](VALIDATION.md).
Memoria da tarefa: [02-microos-cooperativo](../.agents/tasks/02-microos-cooperativo.md).
