# microSO preemptivo C-minus — entrega acadêmica

O processador na FPGA executa kernel, shell, carregador, escalonador, fork e política de arquivos escritos em C-minus. O Arduino Uno fornece caracteres, blocos EEPROM e catálogo imutável de vinte imagens nativas. O PC compila, programa os dispositivos e depois serve de terminal.

## Conteúdo e ferramentas

`compiler/`: frontend Flex/Bison/C e backend Python. `operating_system/preempt/`: kernel, shell e programas automáticos. `operating_system/target/`: biblioteca de construção necessária. `processor/Processor_home_testing/`: projeto físico selecionado, apesar do nome histórico. `programacao_original/`: par congelado SOF/MIF/catálogo e hashes, preservado independentemente de builds novos.

Usar Python 3 (verificado Python 3 do Ubuntu/WSL), GNU make, GCC/G++, Flex, Bison e libfl. No Ubuntu: `sudo apt install python3 make gcc g++ flex bison libfl-dev`. No Windows usar WSL Ubuntu para o compilador, e ferramentas Windows para FPGA. Quartus Prime Lite 20.1.1 com suporte Cyclone IV E; Instalar pelos distribuidores Intel, sem ferramentas proprietárias empacotadas. Arduino IDE 2 ou Arduino CLI com core `arduino:avr@1.8.8`: `arduino-cli core update-index` e `arduino-cli core install arduino:avr@1.8.8`. AVR GCC conhecido: 7.3.0-atmel3.6.1-arduino7. Não é necessário pacote Python externo.

## Construção

Na raiz desta pasta: `make help`, `make compile`, `make images`. `make images` recompila o kernel e as vinte imagens e atualiza catálogo/MIFs. A geração pode variar alocação de registradores entre processos Python; equivalência funcional não significa identidade binária. O snapshot original permanece separado.

`make firmware` compila o Uno sem upload; `make quartus` compila PreemptOS_EP4CE10 sem programar. Configure ARDUINO_CLI e QUARTUS_SH no ambiente se os executáveis não estiverem no PATH. Para Windows sem make: `python -B delivery.py firmware` ou `python -B delivery.py quartus`. `make clean` remove apenas builds/caches regeneráveis; depois use `make images` antes de Quartus. Os hashes em programacao_original/sha256.json identificam os bytes congelados.

O compilador da entrega usa `CMINUS_SOFTWARE_OS=1` no front-end e `software_os=True` no back-end. O perfil antigo `microos`, seus serviços embutidos e a instrução `sys` foram removidos deste pacote. As chamadas `hw_*`, a instrução `trap`, a origem de código dos usuários e os literais compactos do kernel permanecem. O parâmetro `software_os` é passado por nome nas APIs Python; o modo padrão de compilação simples também permanece disponível.

## Hardware e programação explícita

Placa OMDAZZ com chip EP4CE10E22C8N (projeto EP4CE10E22C8), top PreemptOS. Abrir processor/Processor_home_testing/PreemptOS_EP4CE10.qpf. CLOCK_50=PIN23, RESET_N=25, LED=87. CPU 10 kHz, entrada 50 MHz; SoftwareOS.sdc preserva os clocks e exceções SPI. Memória: ROM8192, RAM3072, cache512 palavras de32bits;46/46 M9K ocupados.

A entrega seleciona o top `PreemptOS` no projeto `PreemptOS_EP4CE10`, com quantum de1000 instruções de usuário concluídas. O hardware mantém a implementação preemptiva da última entrega e fixa `PREEMPT_OS=1` como constante interna, sem opção de selecionar o modo antigo. Os ramos legados, o top cooperativo e os displays sem uso foram removidos; as condições de preempção e proteção permanecem. `make images` gera o kernel e o catálogo de `operating_system/preempt`, e `make quartus` compila o projeto preemptivo. Pinagem, clocks e SPI com byte reservado sem CRC foram preservados.

Arduino D10→FPGA P1/11 (CS), D11→P1/7 (MOSI), D13→P1/2 (SCK), D12←P1/3 (MISO), GND comum. Números correspondem à serigrafia, não à contagem de furos. Entradas FPGA são3,3V: manter os conversores/divisores da montagem validada; não aplicar5V direto. O retorno MISO direto experimental não está qualificado eletricamente. Veja HARDWARE.md para alimentação e montagem. QSF é a fonte completa para displays/pinagem.

Na IDE Arduino abrir operating_system/io_module/preempt_os_io/preempt_os_io.ino com seu catalog.h, escolher Uno e porta real e carregar explicitamente. No Quartus Programmer escolher USB-Blaster/JTAG e o novo SOF gerado em processor/Processor_home_testing/preempt_os_ep4ce10_output/, Program/Configure e Start. O sketch simplificado exige reconstruir o SOF: programacao_original/PreemptOS_EP4CE10.sof ainda exige CRC e não é compatível com ele, mesmo trocando catalog.h. Os arquivos congelados em programacao_original/ permanecem preservados; sua reprodução requer o firmware anterior com CRC e o catálogo correspondente. Nunca misturar firmware cooperativo com este SOF. Nenhum build deste pacote programa dispositivos. Upload normal não formata EEPROM.

## Arduino simplificado

O sketch não calcula nem verifica CRC. O oitavo byte das mensagens SPI e os bytes4..7 do cabeçalho EEPROM ficam reservados, preenchidos com zero ao criar o novo formato e ignorados na montagem. Os antigos campos de sequência e CRC não possuem implementação. O frame continua com8bytes; a FPGA deste pacote usa a mesma convenção. Sem CRC, alterações acidentais nos dados podem passar despercebidas.

O armazenamento usa uma área fixa de456bytes: cabeçalho `A5 43 42 02` nos bytes0..3, quatro bytes reservados e sete blocos de64bytes nos bytes8..455. Os demais bytes da EEPROM não são usados. `mount()` apenas reconhece esse cabeçalho; não escolhe bancos nem compara números de gravação. Escritas alteram diretamente o bloco pedido, com um buffer de64bytes e conferência de cada byte gravado. Não há cópia anterior nem recuperação de escrita interrompida: uma queda de energia durante a escrita pode deixar dados parciais. A formatação só publica a validade do volume depois de concluída.

Foram retirados os contadores de diagnóstico e a opção de desligar o eco. O eco de texto fica sempre ativo; desative o eco local do terminal. INPUT/OUTPUT com PID/token, prompts da shell, serviços de E/S, filas, confirmação de recebimento e limites de entrada continuam funcionando. O kernel mantém `fs_mount()` para validar os metadados dos arquivos. Nenhuma montagem formata automaticamente a EEPROM.

### Conversão do armazenamento anterior

O firmware reconhece apenas a versão2. Antes de trocar um firmware com bancos da versão1, leia e preserve um dump binário bruto de1024bytes da EEPROM do Uno com sua ferramenta de programação. Na raiz de `projeto_final`, converta uma cópia com:

```text
python -B tools/convert_eeprom.py eeprom_antes.bin eeprom_v2.bin
```

A ferramenta seleciona o banco válido mais recente e copia seus448bytes de dados para a área fixa. Usa a sequência antiga apenas nessa conversão; não calcula nem verifica CRC. Recusa bancos ambíguos, dumps de tamanho incorreto e qualquer arquivo de saída já existente. O original não é alterado. Os bytes fora da área fixa são preservados no dump, mas ficam sem uso pelo firmware novo.

Depois, grave explicitamente o dump convertido na EEPROM pela ferramenta de programação e carregue o novo sketch. A conversão só cria um arquivo no PC; não acessa nem programa placas. Não use `format` para migrar: ele apaga os arquivos. Não volte ao firmware de dois bancos com o dump convertido; preserve o original para essa finalidade. O formato dos blocos visto pelo kernel e os comandos da shell permanecem iguais.

O diagnóstico serial é simples, sem estatísticas:

- `BOOT preempt_os_io 115200`: o Arduino iniciou; sozinho não comprova comunicação com a FPGA.
- `INFO SPI_HANDSHAKE`: a FPGA confirmou pelo bit ACK o recebimento de uma palavra enviada pelo Arduino. Aparece uma vez por inicialização, depois da primeira confirmação.
- `WARN SPI_NO_VALID`: passaram dois segundos sem receber um frame com cabeçalho e flags válidos. O aviso não se repete enquanto a falha persiste.
- `INFO SPI_RECOVERED`: voltou a chegar um frame válido após um aviso. Indica recuperação da recepção; a confirmação de envio é indicada pelo HANDSHAKE.

Essas mensagens aguardam espaço na saída serial. As verificações de cabeçalho, flags e confirmação de recebimento permanecem; o campo reservado continua sem CRC.

## Início e demonstração

Terminal serial115200, Nova linha, eco local desativado. Reiniciar Uno e depois FPGA. Esperar `microOS C- preempt v3` e prompt `/$ `. Seguir DEMONSTRACAO.md; comandos completos em operating_system/preempt/COMMANDS.md. Não formatar o volume existente para testar atualização.

Limites: dez processos,96 palavras privadas por slot (64dados+32pilha), vinte imagens até512instruções, quatro arquivos até64bytes com nomes1..7caracteres. fork copia contexto e dados, retorna PID/0; não é chamado automaticamente pelos dez programas. API de arquivos desta revisão é a shell. Kernel ocupa8192/8192instruções. A CPU lenta exige esperar o prompt; OUTPUT pode intercalar trechos de texto da shell. Erro SPI transiente recuperado foi registrado no ensaio anterior.

A revisão atual com run auto/carga primeiro não tem ensaio físico concluído. Há evidência anterior das16saídas interativas; faltou ps final. Ainda requer ensaio físico atual, persistência após desligamento e qualificação elétrica/estabilidade SPI.
