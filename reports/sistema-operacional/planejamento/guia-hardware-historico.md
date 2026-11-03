# Historico: documento anterior

> Arquivo historico preservado durante a revisao documental de 2026-10-16.
> O texto abaixo e um retrato anterior, incluindo instrucoes, links e resultados
> da epoca; nao e guia de uso ou montagem atual. Consulte a
> [entrada atual](guia-hardware.md) para o perfil SoftwareOS, kernel C-minus e modulo UNO.
> Nao usar este historico para escolher firmware, ligacoes ou SOF.

---

# Guia de hardware do microOS: UNO R3 e Cyclone IV

> Guia historico do prototipo de kernel RTL/provider PC, rejeitado para a
> disciplina. Para SO C-minus na FPGA e disco no UNO, usar o
> [guia corrigido](../../../operating_system/target/HARDWARE.md).

Entrega de software/RTL consolidada em 2026-10-13. Montagem fisica ainda
pendente: nao foi detectado USB-Blaster nem UNO conectado, e a posicao dos
GPIOs no conector da RZ301 nao esta comprovada. A tabela de sinais abaixo
e definida; os terminais marcados pendentes nao devem ser escolhidos por tentativa.

## 1. O que esta implementado

- Ate quatro programas C-minus estaticos, contexto completo e escalonamento
  cooperativo no novo nucleo RTL: yield, bloqueio e termino.
- Console e provider de arquivos no PC; UNO faz ponte binaria USB/SPI.
- MicroFS em imagem persistente no PC. Nao precisa de microSD nesta versao.
- RAM de 1024 palavras de 32 bits, particoes de 224 palavras; PC e dados locais.
- Display da FPGA mostra os 16 bits baixos da saida em hexadecimal.
  LED e ativo baixo e indica commits; nao e READY nem ACK.
- KEY[0..3] nao participa do console microOS. O projeto legacy conserva
  sua entrada numerica manual, em um perfil separado.

Validado: 103 testes Python, cinco cenarios de equivalencia Python/ModelSim,
SPI negativo e E2E, firmware compilado para UNO e fit/timing interno EP4CE6.
O fit virtual ocupa 6102/6272 LEs (97%) e 200704/276480 bits de memoria (73%),
com folga minima de setup de 3,826 ns e hold de 0,186 ns a 50 MHz. Ha pouca margem de area.
A atribuicao de pinos reais exige novo fit/timing e ensaio eletrico.

## 2. Qual projeto corresponde a qual placa

| Placa/perfil | FPGA configurado | Projeto |
|---|---|---|
| RZ301 domestica, alvo inicial | EP4CE6E22C8 | processor/Processor_home_testing/MicroOS.qpf |
| RZ301, ensaio legacy manual | EP4CE6E22C8 | processor/Processor_home_testing/Processor_home_testing.qpf |
| Universitaria DE2-115 | EP4CE115F29C7 | processor/Processor/ |

A marcacao fisica do chip vence o nome generico Cyclone IV. Nao programar SOF
de EP4CE6 em EP4CE115 ou vice-versa. O novo perfil microOS foi sintetizado
apenas para o EP4CE6; a adaptacao da DE2-115 nao foi realizada nesta entrega.

## 3. Diagrama geral

```text
PC: terminal Python + imagem MicroFS
   |
   | USB de dados, serial binaria 115200 baud
   v
Arduino UNO R3 (logica 5 V)
   |
   | SPI modo 0, 125 kHz; quadros CRC + sequencia
   v
Conversao de nivel direcional
   |
   | logica 3,3 V no lado FPGA
   v
GPIOs CONFIRMADOS do conector RZ301
   |
   v
FPGA: ponte SPI -> escalonador -> quatro contextos + ROM/RAM
                           |
                           +--> display hexadecimal local

PC ------ USB-Blaster ------ conector JTAG da RZ301
              somente programacao, nao console

UNO GND -------------------- RZ301 GND (referencia comum)
UNO: alimentacao USB propria
RZ301: fonte/entrada indicada no manual da sua revisao
Nao unir as saidas reguladas 5 V/3,3 V das duas placas.
```

```mermaid
flowchart LR
    PC["PC: terminal e MicroFS"] <-->|USB serial| UNO["UNO R3"]
    UNO <-->|SPI e conversao de nivel| FPGA["RZ301: ponte e kernel"]
    FPGA --> ROM["Programas estaticos em ROM"]
    FPGA --> RAM["Contextos e memoria"]
    FPGA --> DISP["Display"]
    BL["USB-Blaster"] -->|JTAG| FPGA
```

## 4. Material para a bancada

| Item | Finalidade |
|---|---|
| UNO R3 e cabo USB de dados | Firmware ponte e terminal |
| RZ301 com EP4CE6E22C8 e fonte adequada | Executar o microOS |
| USB-Blaster e cabo JTAG compativel | Programar a FPGA |
| Conversor direcional 5->3,3 V, tres canais | SCK, MOSI e CS |
| Conversao de retorno 3,3->5 V compativel | MISO para UNO |
| Jumpers curtos/etiquetas/adaptadores | Conector real da RZ301 |
| Multimetro | Continuidade e niveis estaveis |
| Analisador logico compativel, opcional | Clocks, quadros e ACKs |

Nao e necessario comprar SD para esta implementacao. O disco simulado e um
arquivo no PC. Transferi-lo para SD exige outro backend, firmware e testes.

## 5. O que liga em que

| UNO R3 | Sentido | Conversao | Sinal FPGA | Conector/terminal/pino FPGA |
|---|---|---|---|---|
| D13 / SCK | UNO -> FPGA | 5->3,3 V | SPI_SCK | Pendente de esquema/revisao |
| D11 / MOSI | UNO -> FPGA | 5->3,3 V | SPI_MOSI | Pendente de esquema/revisao |
| D10 / CS | UNO -> FPGA | 5->3,3 V | SPI_CS_N | Pendente de esquema/revisao |
| D12 / MISO | FPGA -> UNO | Nivel compativel de retorno | SPI_MISO | Pendente de esquema/revisao |
| GND | Referencia comum | Sem conversao | GND da placa | Identificar GND no header |

Fonte UNO: [pinout oficial](https://docs.arduino.cc/resources/pinouts/A000066-full-pinout.pdf).
Nao usar D2..D5 do sketch antigo como esta SPI. Nao ligar clocks entre placas:
CLOCK_50 e o oscilador local. Reset usa o controle local RESET_N.

### Como preencher a ultima coluna

1. Desligar as placas e retirar suas alimentacoes.
2. Conferir modelo/revisao, esquema, nome do header, marca de pino 1 e sentido
   da vista do desenho. Vista inferior pode espelhar os terminais.
3. Escolher quatro GPIOs expostos, com banco VCCIO de 3,3 V, sem outros drivers
   ou perifericos conflitantes. A familia Cyclone IV nao define o header.
4. Registrar para cada fio: nome do sinal, conector, terminal, rede e pino
   do encapsulamento. Conferir continuidade em pontos acessiveis quando viavel.
5. Conferir GND identificado e ausencia de curto. Nao soldar jumpers nas
   pernas do FPGA e nao confundir PIN_88 com terminal 88 de um header.
6. Atualizar a pinagem Quartus conforme secao 8 antes de programar.

KEY[0..3] pode compartilhar redes com chaves da placa. Uma chave fechando para
GND conflita com uma saida forcando alto. Nao reutilizar essas redes como SPI
sem conferir o circuito e sua acessibilidade. O QSF atual nao fornece quatro
GPIOs SPI fisicos aprovados.

## 6. Conversao de nivel

```text
UNO D13 (5V) ---> buffer 5->3,3 ---> FPGA SPI_SCK
UNO D11 (5V) ---> buffer 5->3,3 ---> FPGA SPI_MOSI
UNO D10 (5V) ---> buffer 5->3,3 ---> FPGA SPI_CS_N

UNO D12 (5V) <--- buffer 3,3->5 <--- FPGA SPI_MISO
UNO D10 -------- controle OE_N desse buffer de retorno (*)

UNO GND -------------------------- FPGA GND
(*) Saida habilitada so com CS baixo, liberada com CS alto.
```

Exemplo para elaborar a montagem com componentes identificados:

- SN74LVC125A alimentado em 3,3 V para os tres sinais UNO->FPGA;
  suas entradas aceitam 5 V. OE alto desabilita a saida. Conferir breakout,
  desacoplamento e habilitacao no [datasheet TI](https://www.ti.com/lit/ds/symlink/sn74lvc125a.pdf).
- SN74AHCT125 alimentado em 5 V para retorno; entrada TTL com VIH minimo de 2 V.
  Um canal recebe MISO em 3,3 V e entrega sinal de 5 V ao UNO. OE_N pode receber o CS
  original do UNO. [Datasheet TI](https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf).
- Identificar entradas A/saidas Y/OE/VCC/GND pelo encapsulamento e pelo breakout.
  Nao substituir LVC/AHCT por HC apenas por nomes parecidos.
- Manter canais nao usados desabilitados e entradas em niveis definidos.
  Tratar habilitacao durante power-up conforme datasheet. O CS do lado FPGA
  precisa ficar alto/inativo enquanto a ponte estiver desabilitada.
- A fonte de 3,3 V do conversor deve ser identificada e ter capacidade para a
  carga; nao unir reguladores nem alimentar a RZ301 pelo pino 3,3 V do UNO.

Um modulo bidirecional generico nao comprova compatibilidade com sinais
push-pull SPI. Validar o componente escolhido e os dois sentidos. O exemplo
acima e um circuito a conferir, nao uma montagem ensaiada neste PC.

## 7. Testar primeiro sem fio FPGA

Na raiz do repositorio:

```powershell
python -B -m operating_system.build
python -B -m operating_system.verify
python -B -m operating_system.console --script operating_system/programs/console-demo.txt
```

Esperado: contadores 1..4 e 101..104; PID 2 fica BLOCKED enquanto pares terminam.
Enviar `send 2 -17` libera essa tarefa; ela imprime -17 e 2. Arquivo demo contem
AB e newline, persiste apos remontagem e fsck retorna ok=True.

## 8. Gerar e validar o projeto FPGA

```powershell
python -B tools/run_microos_rtl.py --fit
python -B tools/run_microos_spi_tests.py
```

Esses comandos geram evidencias em processor/Processor_home_testing/microos_build
e operating_system/build/spi-test. O projeto MicroOSFit gerado injeta bases,
comprimentos e MIFs do manifesto. Compilar manualmente um top com parametros
antigos nao acompanha automaticamente fontes novas.

**O SOF produzido pelo perfil virtual nao deve ser programado na placa.**
Para uma revisao fisica de montagem:

1. Partir do MicroOSFit.qsf gerado com o manifesto correto, em uma revisao
   Quartus separada, com diretorio proprio de produtos.
2. Remover VIRTUAL_PIN apenas dos quatro sinais SPI e atribuir LOCATION e
   IO_STANDARD 3,3-V LVTTL aos GPIOs verificados na secao 5.
3. Definir parametro top-level `VIRTUAL_SPI=0`. Sem isso, MISO nao libera a
   linha em CS alto, pois o modo de fit virtual usa saida sem tri-state.
4. Manter CLOCK_50/PIN_23, RESET_N/PIN_25 e os pinos onboard de display/LED
   do perfil RZ301. Nao transplantar a pinagem DE2-115.
5. Conferir banco, conflitos de pinos, fontes/MIF, parametros por tarefa e CDC.
   As cadeias SCK/MOSI/CS tem duas etapas e identificacao explicita Quartus.
6. Executar compile completo, Fitter e TimeQuest. Exigir ausencia de IO
   autoatribuido, fit e timing aprovados para os pinos reais.
7. Conferir o timing externo SPI no projeto fisico: o SDC de fit virtual
   exclui esses caminhos e nao certifica atrasos de cabo/conversor.
8. No Programmer: USB-Blaster, modo JTAG, dispositivo detectado igual ao
   escolhido, SOF da revisao fisica e Program/Configure. Usar SOF volatil
   para o primeiro ensaio; nao alterar configuracao permanente.

O display do microOS e hexadecimal; por exemplo, 104 decimal aparece como 0068.
O parametro VIRTUAL_SPI=0 e a alta impedancia do wrapper passaram em simulacao;
isso nao substitui medir/validar o barramento real.

## 9. Carregar o UNO e montar

1. Manter os fios de sinal FPGA desconectados. Na IDE Arduino selecionar
   UNO/porta correta e carregar
   operating_system/io_module/microos_bridge/microos_bridge.ino.
2. Esta ponte usa serial BINARIA a 115200 baud. Nao esperar ajuda textual no Monitor
   Serial e nao usar o sketch legacy para comandos de SO.
3. Desligar tudo. Montar conversores, GND comum e fios rotulados, mantendo
   saidas UNO->FPGA desabilitadas durante a preparacao.
4. Alimentar as placas pelas entradas corretas e confirmar tensoes. Antes
   de ligar ao FPGA, conferir que o lado de 3,3 V nao recebe 5 V.
5. Desligar novamente, ligar os GPIOs aprovados e religar. Programar a
   FPGA com a revisao FISICA aprovada. Confirmar CS inativo alto e SCK baixo
   antes de habilitar os buffers.
6. Acionar/soltar o reset local. Boot deixa tarefas UNUSED; elas iniciam por
   START do terminal. Reset tambem invalida requests antigos.
7. Abrir uma nova sessao do terminal e iniciar os programas:

```powershell
python -m pip install pyserial
python -B -m operating_system.console --port COM_DO_UNO
```

```text
ps
run 0
run 1
run 2
run 3
wait 2
ps
send 2 -17
wait 1
ps
ls
cat demo
fsck
```

COM_DO_UNO e um placeholder: substituir pela porta identificada na IDE.
Neste ensaio nenhuma porta UNO foi detectada; COM3..COM6 eram Bluetooth.
O provider PC precisa continuar aberto para atender I/O e arquivos. Ao sair,
quit faz flush. Reiniciar a FPGA exige drenar a sessao antiga/reabrir o terminal
e reiniciar as tarefas; os tokens de 8 bits nao sao protecao ilimitada de replay.
Desabilitar os buffers antes de desligar/reprogramar uma placa.

## 10. Roteiro de diagnostico

| Sintoma | O que conferir |
|---|---|
| USB-Blaster nao detectado | Cabo, driver, alimentacao e orientacao JTAG |
| UNO nao aparece | Cabo USB de dados, modelo/porta e driver USB |
| STATUS timeout | Ponte/sketch correto, terminal binario, CS, GND, conversores, SOF fisico |
| NACK -16 | Tarefa ativa ou fila ocupada; conferir ps e retry |
| NACK -22/-14 | Formato, PID, endereco ou limite da particao |
| Programa parado BLOCKED | EVENT pendente; provider conectado e entrada disponivel |
| Programa nao alterna | Ausencia de yield/bloqueio/termino; nao ha preempcao |
| MISO sempre dirigido | VIRTUAL_SPI=0, OE do buffer e CS alto |
| Arquivo inacessivel/EBUSY | Descritores abertos ou volume nao montado; ps, mount e fsck |
| Volume corrupto | Preservar imagem, fsck diagnostica; format so se apagar for desejado |
| Display parece diferente | Hexadecimal de 16 bits, ordem/polaridade e multiplexacao |
| Modelo passa, placa falha | Manifesto/MIF/SOF iguais, fit/timing real, CDC e medidas de sinal |

Multimetro comprova tensoes estaveis, nao CRC nem pulsos. Analisador deve
suportar os niveis medidos; prender sua referencia a GND antes das pontas.

## 11. Registro do ensaio fisico pendente

Registrar revisoes, conversores, fonte, foto anotada, mapa conector/terminal,
commit, manifesto, MIF/SOF, firmware, tensoes, entradas/saidas e erros.
Somente depois desse ensaio chamar a montagem de funcional em placa.

Fontes locais: [contrato](../../../operating_system/CONTRACT.md),
[uso e limites](../../../operating_system/README.md),
[QSF](../../../processor/Processor_home_testing/MicroOS.qsf),
[wrapper](../../../processor/Processor_home_testing/MicroOS.v),
[referencia RZ301](../../../.agents/skills/01-home-testing-fpga/references/rz301-board.md).
A entrada legacy 0..7 permanece descrita no
[README legacy](../../../operating_system/io_module/README.md).
