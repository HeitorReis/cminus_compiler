# microSO preemptivo C-minus — entrega acadêmica

O processador na FPGA executa kernel, shell, carregador, escalonador, fork e política de arquivos escritos em C-minus. O Arduino Uno fornece caracteres, blocos EEPROM e catálogo imutável de vinte imagens nativas. O PC compila, programa os dispositivos e depois serve de terminal.

## Conteúdo e ferramentas

`compiler/`: frontend Flex/Bison/C e backend Python. `operating_system/preempt/`: kernel, shell e programas automáticos. `operating_system/target/`: biblioteca de construção necessária. `processor/Processor_home_testing/`: projeto físico selecionado, apesar do nome histórico. `programacao_original/`: par congelado SOF/MIF/catálogo e hashes, preservado independentemente de builds novos.

Usar Python 3 (verificado Python 3 do Ubuntu/WSL), GNU make, GCC/G++, Flex, Bison e libfl. No Ubuntu: `sudo apt install python3 make gcc g++ flex bison libfl-dev`. No Windows usar WSL Ubuntu para o compilador, e ferramentas Windows para FPGA. Quartus Prime Lite 20.1.1 com suporte Cyclone IV E; Instalar pelos distribuidores Intel, sem ferramentas proprietárias empacotadas. Arduino IDE 2 ou Arduino CLI com core `arduino:avr@1.8.8`: `arduino-cli core update-index` e `arduino-cli core install arduino:avr@1.8.8`. AVR GCC conhecido: 7.3.0-atmel3.6.1-arduino7. Não é necessário pacote Python externo.

## Construção

Na raiz desta pasta: `make help`, `make compile`, `make images`. `make images` recompila o kernel e as vinte imagens e atualiza catálogo/MIFs. A geração pode variar alocação de registradores entre processos Python; equivalência funcional não significa identidade binária. O snapshot original permanece separado.

`make firmware` compila o Uno sem upload; `make quartus` compila PreemptOS_EP4CE10 sem programar. Configure ARDUINO_CLI e QUARTUS_SH no ambiente se os executáveis não estiverem no PATH. Para Windows sem make: `python -B delivery.py firmware` ou `python -B delivery.py quartus`. `make clean` remove apenas builds/caches regeneráveis; depois use `make images` antes de Quartus. Os hashes em programacao_original/sha256.json identificam os bytes congelados.

## Hardware e programação explícita

Placa OMDAZZ com chip EP4CE10E22C8N (projeto EP4CE10E22C8), top PreemptOS. Abrir processor/Processor_home_testing/PreemptOS_EP4CE10.qpf. CLOCK_50=PIN23, RESET_N=25, LED=87. CPU 10 kHz, entrada 50 MHz; SoftwareOS.sdc preserva os clocks e exceções SPI. Memória: ROM8192, RAM3072, cache512 palavras de32bits;46/46 M9K ocupados.

Arduino D10→FPGA P1/11 (CS), D11→P1/7 (MOSI), D13→P1/2 (SCK), D12←P1/3 (MISO), GND comum. Números correspondem à serigrafia, não à contagem de furos. Entradas FPGA são3,3V: manter os conversores/divisores da montagem validada; não aplicar5V direto. O retorno MISO direto experimental não está qualificado eletricamente. Veja HARDWARE.md para alimentação e montagem. QSF é a fonte completa para displays/pinagem.

Na IDE Arduino abrir operating_system/io_module/preempt_os_io/preempt_os_io.ino com seu catalog.h, escolher Uno e porta real e carregar explicitamente. No Quartus Programmer escolher USB-Blaster/JTAG e o novo SOF gerado em processor/Processor_home_testing/preempt_os_ep4ce10_output/, Program/Configure e Start. O sketch simplificado exige reconstruir o SOF: programacao_original/PreemptOS_EP4CE10.sof ainda exige CRC e não é compatível com ele, mesmo trocando catalog.h. Os arquivos congelados em programacao_original/ permanecem preservados; sua reprodução requer o firmware anterior com CRC e o catálogo correspondente. Nunca misturar firmware cooperativo com este SOF. Nenhum build deste pacote programa dispositivos. Upload normal não formata EEPROM.

## Arduino simplificado

O sketch não calcula nem verifica CRC. O oitavo byte das mensagens SPI e os bytes6..7 de cada banco EEPROM ficam reservados, escritos como zero e ignorados nas verificações de integridade. O frame continua com8bytes e o cabeçalho EEPROM com8bytes; os dados mantêm suas posições. A FPGA deste pacote usa a mesma convenção. Volumes anteriores continuam legíveis, mas novas gravações não têm CRC válido para o firmware antigo. Sem CRC, alterações acidentais nos dados podem passar despercebidas.

Foram retirados os contadores de diagnóstico e a opção de desligar o eco. O eco de texto fica sempre ativo; desative o eco local do terminal. INPUT/OUTPUT com PID/token, prompts da shell, serviços de E/S, filas, confirmação de recebimento, limites de entrada e gravação em dois bancos EEPROM continuam funcionando. A conferência da gravação EEPROM também permanece.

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
