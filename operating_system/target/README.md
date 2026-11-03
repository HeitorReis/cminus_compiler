# SO em C-minus na FPGA

Este diretorio preserva o perfil **cooperativo** anteriormente testado.
A continuacao com timer, dez programas, carga e fork em C-minus esta em
[preempt/README.md](../preempt/README.md), com outro sketch e projeto Quartus.

Atualizacao de2026-11-02: [shell textual em C-minus](SHELL.md), com interpretacao
dos comandos na FPGA. O UNO apenas captura/apresenta texto e atende blocos.
Build `--console shell`: kernel.cm + shell.cm + scheduler.cm, ROM8032/8192 e
dados981/1024. Projeto fisico SoftwareOS_Shell_EP4CE10.qpf, mesmo mapaP1.
Demo numerica preservada: kernel.cm + demo.cm + scheduler.cm, ROM4068/4096 e
dados742/1024. O builder seleciona explicitamente fontes e pastas de imagens.
Ambas usam a mesma RAM2048 e ISA. A shell nao executa arquivos do disco.

Correcao arquitetural implementada em 2026-10-14. O perfil anterior com escalonador
RTL e MicroFS Python no PC nao atende ao objetivo da disciplina e nao deve ser
usado como evidencia de um kernel C-minus.

Fechamento em 2026-10-15: modelo, kernel no RTL original,43 testes do alvo e
103 regressoes anteriores aprovados. Fit interno EP4CE6:55% de logica e71%
de memoria, com clocks auditados. A montagem fisica continua pendente.

## Distribuicao correta

| Local | Responsabilidade |
|---|---|
| FPGA, codigo C-minus compilado | Kernel, PCBs, escalonamento cooperativo, bloqueio, sistema de arquivos e interface de comandos. |
| FPGA, RTL | Datapath original e mecanismos de contexto, memoria e E/S nao bloqueante. Nao escolhe a proxima tarefa. |
| Arduino UNO R3 | Modulo E/S: captura serial, apresentacao de saidas e disco de blocos persistente em EEPROM. |
| PC | Terminal serial simples, sem filesystem ou escalonador em producao. |

O modelo Python e apenas bancada para executar e verificar as instrucoes
compiladas. Nao interpreta tarefas, nao decide PID nem substitui o kernel.
O contrato de fronteiras esta em [CONTRACT.md](CONTRACT.md), a API em
[KERNEL.md](KERNEL.md) e o protocolo/disco do UNO em [IO.md](IO.md).

## Guias de uso e ligacao

- [Continuar pelo WSL e abrir o projeto correto no Quartus](PASSO_A_PASSO_WSL.md).
- [Roteiro de uso](USAGE.md): build, upload UNO, terminal, menu e persistencia.
- [Montagem fio a fio](HARDWARE.md#31-onde-cada-fio-vai): D10/CS, D11/MOSI,
  D13/SCK pela conversao 5/3,3 V; MISO por buffer ate D12; GND comum.
- [Fotos da bancada e identificacao do chip](HARDWARE.md#34-o-que-a-foto-da-bancada-confirma).

Atualizacao de 2026-11-02: novo SoftwareOS_EP4CE10.qpf/qsf, P1 11/7/2/3,
VIRTUAL_SPI=0 e MIFs do kernel. Fit com pinos reais e timing interno passaram
(34% logica,46% memoria). O baseline SoftwareOS continua EP4CE6/virtual.
Eletrica/SPI externo e ensaio FPGA-UNO seguem pendentes. Nao aplicar5V direto.

## Compilar e verificar

Na raiz do repositorio, com Python e toolchain C/Flex/Bison no WSL Ubuntu:

```powershell
python -B -m operating_system.target.build operating_system/target/kernel.cm
python -B -m operating_system.target.verify --report operating_system/target/build/acceptance.json
python -B -m unittest discover -s operating_system/target -v
python -B tools/run_software_os_kernel.py
python -B tools/run_software_os_rtl.py --fit
python -B tools/run_software_os_spi.py
```

Na demo numerica atual, kernel e tarefas ocupam4068/4096 palavras de codigo;
dados e literais ocupam742/1024 palavras estaticas. O builder usa o compilador
existente, com CMINUS_SOFTWARE_OS=1 e software_os=True. SYS do prototipo nao
faz parte deste perfil. Produtos gerados ficam em target/build, ignorado no Git.
Modificar programas exige recompilar a ROM, nao copiar arquivo para o disco.

O teste de aceite executa essas instrucoes numa unica CPU modelada, sem
escalonador Python. ModelSim executa a mesma imagem em integrated.v, com
kernel/tarefas decidindo todas as trocas e operacoes de arquivos.

## Limites de projeto

Um espaco de enderecos compartilhado, ROM com kernel/tarefas estaticos,
RAM de 2048 palavras de 32 bits e tres pilhas de tarefas de 256 palavras.
Nao ha preempcao, MMU ou isolamento forte. O SO nao pode garantir seguranca de
ponteiros arbitrarios apenas porque as pilhas foram separadas por convencao.

O disco inicial usa a EEPROM interna de 1024 bytes do UNO: sete blocos logicos
de 64 bytes com snapshots redundantes. E pequeno e tem desgaste/latencia de
escrita. O filesystem oferece quatro arquivos de ate 64 bytes, nomes de sete
caracteres e um handle por PID. Fica em C-minus; o Arduino nao administra nomes de
arquivos. Nao e necessario supor um modulo SD que nao foi confirmado.

## Estado e bancada

Kernel compilado e ensaiado em modelo de instrucoes e no datapath original
em ModelSim: pares avancam com INPUT pendente; arquivo persiste entre dois
boots do bench; formatacao e explicita. Firmware UNO compilado e testado com
shims de hardware, sem upload. Os testes/fit do prototipo anterior nao validam
esta arquitetura. Fit/timing e limites atuais estao em [VALIDATION.md](VALIDATION.md).

Para fechar o timing, a instrucao DIV tem execucao iterativa somente neste
perfil; a ISA e o controle cooperativo em C-minus permanecem. Caminhos do
perfil legado nao foram substituidos. A menor folga interna e0.058ns e nao
garante que o novo fit com pinos fisicos tera a mesma margem.

Em 2026-10-26 os closes permitiram selecionar P1 [11/7/2/3] para
CS/MOSI/SCK/MISO e ler EP4CE10E22C8N no chip. Em 2026-11-02 foi criada a
revisao separada SoftwareOS_EP4CE10 com fit/timing interno aprovado. A
conversao de nivel e o teste eletrico/SPI externo ainda precisam de bancada.
Nao programar SOF de portas virtuais nem reutilizar a pinagem da DE2-115. O
[guia de bancada corrigido](HARDWARE.md) descreve as ligacoes e o reset coordenado.

O cliente do PC apenas encaminha linhas e mostra bytes recebidos:

```powershell
python -m pip install pyserial
python -B -m operating_system.target.terminal --port COM_DO_UNO
```

COM_DO_UNO deve ser substituido pela porta real. Esse terminal nao executa
nenhum servico de arquivos ou de processos. O firmware pede um inteiro por
linha. No menu C-minus: 0 termina; 1 executa a demo de arquivo pedindo um byte;
2 pede confirmacao 12345 para formatar; 3 mostra estados; 4 mostra o contexto
salvo do PID 0. O numero 700 na saida marca o proximo comando.
