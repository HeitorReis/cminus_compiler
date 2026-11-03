# Depois de compilar o kernel: WSL, Quartus e primeira bancada

Para a shell nova (`ls`, `cat`, `nano`), seguir [SHELL.md](SHELL.md), incluindo
build --console shell e SoftwareOS_Shell_EP4CE10.qpf. Este roteiro abaixo e
da demo numerica anterior. A fiacao e o dispositivo EP4CE10 sao os mesmos.

Perfil da placa fotografada: OMDAZZ EP4CE10E22C8N. Projeto separado:
`processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf`.
Nao usar `SoftwareOS.qpf` (EP4CE6 com SPI virtual), `MicroOS.qpf` ou
`Processor_home_testing.qpf` neste roteiro. O kernel continua sendo C-minus.

## 1. Conferir o SO compilado no WSL

No terminal Ubuntu, depois do build que ja foi indicado:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler
python3 -B -m operating_system.target.verify
```

O resultado deve conter `"status": "PASS"`. Esse ensaio nao usa as placas.
Nao alterar/recompilar as imagens enquanto o Quartus estiver compilando.

## 2. Compilar a FPGA

Continuar no WSL e executar, uma linha de cada vez:

```bash
cd /mnt/d/LocalVSCodes/cminus_compiler/processor/Processor_home_testing
/mnt/d/intelFPGA/20.1/quartus/bin64/quartus_sh.exe --flow compile SoftwareOS_EP4CE10
```

O comando chama o Quartus Windows a partir do WSL. Nao requer abrir PowerShell.
O caminho corresponde a instalacao local verificada. Se a instalacao mudar,
ajustar o caminho do executavel, nao o nome do projeto.

Alternativa pela janela do Quartus: `File > Open Project`, escolher
[SoftwareOS_EP4CE10.qpf](../../processor/Processor_home_testing/SoftwareOS_EP4CE10.qpf)
e usar `Processing > Start Compilation`.

O projeto ja define dispositivo EP4CE10E22C8, SPI fisico e MIFs do kernel em
`operating_system/target/build/`. Nao e necessario colar o codigo C-minus
no Quartus ou adicionar manualmente cada arquivo Verilog.

Arquivo de programacao gerado, relativo a pasta do projeto:

```text
software_os_ep4ce10_output/SoftwareOS_EP4CE10.sof
```

Nao usar apenas a existencia de um SOF como prova: conferir compilacao sem
erros e os relatorios de timing. A versao mantem exclusoes dos caminhos
externos SPI no SDC; o fit qualifica clocks internos, nao tensoes, cabos,
divisores ou a leitura de 3,3 V pelo UNO. Nao foi realizado ensaio fisico
FPGA-UNO. A pinagem real nao transforma o arquivo em produto certificado.

## 3. Preparar o Programmer sem iniciar a gravacao

Antes de energizar o conjunto, conferir a montagem conforme
[HARDWARE.md](HARDWARE.md). Divisores, GND, direcao de cada fio, ausencia de
LCD em J4 e comportamento do retorno MISO precisam ser revisados. Nao aplicar
5 V a GPIO FPGA. Nao deixar uma placa desligada recebendo sinais da outra.

1. Com as placas desligadas, desconectar os quatro sinais SPI para programar
   a FPGA isoladamente. O sketch UNO ja deve estar carregado.
2. Conectar o USB-Blaster ao JTAG da FPGA, respeitando orientacao do cabo.
   Alimentar a FPGA pela entrada apropriada; nao assumir que Blaster a alimenta.
3. No Quartus, abrir o projeto EP4CE10 indicado e ir a `Tools > Programmer`.
4. Em `Hardware Setup`, selecionar USB-Blaster. Se nao aparecer, parar para
   conferir cabo, driver e alimentacao; nao selecionar outro dispositivo por tentativa.
5. Selecionar modo `JTAG` e usar `Auto Detect`. Conferir dispositivo coerente
   com o EP4CE10 fotografado. Nao prosseguir se aparecer outro FPGA.
6. Na linha correspondente ao FPGA, usar `Change File` ou `Add File` para
   escolher `software_os_ep4ce10_output/SoftwareOS_EP4CE10.sof`. Evitar uma
   segunda linha duplicada do FPGA. Marcar `Program/Configure` nessa linha.

**Parar aqui se a montagem/relatorios nao estiverem conferidos.** O agente
nao executou Start nem programou a placa. O passo abaixo e instrucao para o
ensaio controlado pelo usuario, nao resultado fisico ja obtido.

## 4. Gravar e iniciar uma sessao, apos a revisao da bancada

1. No Programmer, clicar `Start` e aguardar a indicacao de sucesso. Se falhar,
   guardar a mensagem; nao mudar dispositivo/pinagem para forcar a gravacao.
2. A programacao SOF e volatil: desligar a FPGA perde a configuracao. Neste
   primeiro ensaio nao gravar memoria de configuracao permanente.
3. Desligar as placas antes de recolocar sinais. Reconectar a montagem
   conferida e alimentar seguindo sua sequencia segura, com GND comum.
4. Manter o botao RESET da FPGA pressionado. Na IDE Arduino, abrir o Monitor
   Serial da porta do UNO. A ultima porta confirmada pelo log de upload do
   usuario foi COM9; conferir novamente caso o Windows tenha mudado a porta.
5. Selecionar `115200 baud` e envio com `Nova linha`. A abertura pode reiniciar
   o UNO. Aguardar sua inicializacao antes de soltar RESET da FPGA; para
   confirmar o fim do boot, observar polls SPI/CS com instrumento. O sketch
   atualizado imprime BOOT, mas isso nao e confirmacao de sincronizacao
   nem substitui o reset coordenado.
6. Soltar RESET. Esperado: linhas `OUTPUT` e `INPUT`. Manter o primeiro INPUT
   sem resposta por um momento e conferir os contadores 1..4 e 101..104.
7. Quando solicitado, enviar apenas `65` e Enter. Nao enviar PID junto.

## 5. Disco novo e menu

EEPROM nova pode retornar -5, sem formatacao automatica. `700` anuncia menu.
Enviar numeros so depois do INPUT correspondente:

| Enviar | Resultado |
|---|---|
| 2, depois 12345 no proximo INPUT | Formatar; apaga o volume EEPROM |
| 1, depois 65 no proximo INPUT | Ler arquivo demo anterior e escrever A |
| 3 | Consultar estados |
| 4 | Consultar contexto salvo do PID 0 |
| 0 | Encerrar a tarefa do menu, nao desligar as placas |

Se nao houver texto, nao formatar por tentativa: conferir porta, sketch,
imagem SOF e reset coordenado primeiro. MISO direto e apenas tentativa de
bancada sem garantia de nivel alto; um divisor no retorno piora a margem.
Nao aumentar SPI acima de125kHz para tentar resolver falha de enlace.

## 6. Monitor serial totalmente vazio

Primeiro testar o UNO sozinho para separar USB de SPI:

1. Com ambas as placas desligadas, desconectar os quatro fios de comunicacao.
   Conectar apenas o UNO ao PC por USB para esse teste.
2. Na IDE, reabrir a fonte atualizada
   [software_os_io.ino](../io_module/software_os_io/software_os_io.ino).
   Confirmar no codigo a linha `BOOT software_os_io 115200`; uma aba antiga
   da IDE pode ainda conter a versao anterior. Nao sobrescrever a nova fonte
   com uma copia antiga ao fechar o editor.
3. Selecionar Arduino Uno e a porta real do USB, fechar Monitor Serial e usar
   Carregar. Aguardar upload concluido. Nenhum upload foi executado pelo agente.
4. Abrir Monitor Serial a115200, pressionar e soltar RESET do UNO e aguardar.
   Deve aparecer BOOT. Sem FPGA, e esperado um WARN SPI_NO_VALID apos cerca
   de2s; MISO desconectado pode produzir bytes0,255 ou variaveis. O aviso nao
   se repete enquanto o mesmo estado de erro persistir.
5. Copiar BOOT e os avisos, se houver, para o diagnostico. Nao formatar EEPROM
   nem regravar FPGA para tentar corrigir a ausencia dessas mensagens USB.

Interpretacao limitada ao que o firmware consegue observar:

| Observacao | Proximo foco |
|---|---|
| Nenhum BOOT apos RESET no UNO isolado | Porta,115200,cabo/USB,upload da nova fonte |
| BOOT e depois silencio | Pode ser normal com enlace saudavel ou INPUT pendente; nao ha mais STATUS periodico |
| WARN SPI_NO_VALID | Na janela so houve frames rejeitados; conferir FPGA e fiacao apos teste USB |
| WARN SPI_BAD | Ha frames validos e rejeitados; enlace ainda apresenta erros |
| INFO SPI_RECOVERED | Uma janela voltou a receber somente frames validos; nao comprova kernel/MOSI/console completo |
| BOOT repetindo sem reset manual | Possiveis reinicios/alimentacao; nao atribuir causa sem medir |

Depois do teste USB, desligar antes de reconectar sinais e repetir a sessao
coordenada. Se a FPGA ficou sem alimentacao, seu SOF volatil deve ser gravado
novamente. A instrumentacao UART nao exige recompilar o SOF: RTL/kernel nao
foram alterados. Ela nao e uma correcao comprovada da falha fisica.

## 7. Medir os divisores com nivel fixo

Se USB/loopback local funcionam mas ha muitos frames invalidos com a FPGA,
conferir primeiro resistencias e GND com tudo desenergizado. Para tensao,
nao interpretar a media de pulsos SPI como se fosse seu nivel alto.

O sketch temporario [voltage_check.ino](../io_module/voltage_check/voltage_check.ino)
mantem D10/D11/D13 altos de forma continua, sem SPI ou acesso a EEPROM.
Seguir o [roteiro de medicao](../io_module/voltage_check/README.md): FPGA
desconectada dos sinais e desligada, retirar jumper D11-D12, alimentar apenas
UNO por USB. Preta emCOM/GND; vermelha emV/ohms; selecionar VDC20V, nao ohms.
Medir A antes do1kohm e B na juncao com1,5kohm: esperado A~5V, B~3V.
Enviar0 no Monitor Serial para fixar as tres saidas baixas e verificar A/B~0V.

Esse firmware e somente para medicao. Ao terminar, recarregar software_os_io
antes de esperar BOOT/INPUT/OUTPUT ou retomar o SO. Nao reconectar FPGA
durante a medicao de bancada. Tensoes corretas em DC nao certificam pulsos
SPI ou o nivel logico do retorno MISO.
