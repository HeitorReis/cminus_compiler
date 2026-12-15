#include <Arduino.h>
#include <SPI.h>
#include <EEPROM.h>
#include <avr/eeprom.h>
#include "catalog.h"

namespace SoftwareOsIo {
enum : uint8_t { OP_INPUT = 1, OP_OUTPUT = 2, OP_READBLOCK = 3, OP_WRITEBLOCK = 4, OP_FORMAT = 5,
                 OP_READLINE = 6, OP_WRITETEXT = 7, OP_CONSOLE_INFO = 8, OP_READLINE_PROMPT = 9,
                 OP_CODE = 10, OP_HEADER = 11, OP_DATA = 12 };
// Resultados: 0 sucesso, -5 falha de entrada/saída, -16 ocupado, -22 argumento inválido.
enum : int32_t { STATUS_OK = 0, STATUS_EIO = -5, STATUS_EBUSY = -16, STATUS_EINVAL = -22 };
const uint8_t CS_PIN = 10;
const uint16_t PAYLOAD_SIZE = 448; // Sete blocos de 64 bytes.

struct Disk {
  // A EEPROM tem dois bancos de 512 bytes; um preserva os dados enquanto o outro é gravado.
  // Cabeçalho: byte 0 marca a validade, 1..2 guardam 'C' e 'B', 3 guarda a versão 1.
  // Bytes 4..5 guardam o número da gravação; 6..7 são reservados; 8..455 guardam os dados.
  enum Phase : uint8_t { IDLE, SNAPSHOT, INVALIDATE, CHECK_INVALID, BODY, VERIFY, PUBLISH, CONFIRM };
  uint8_t image[PAYLOAD_SIZE];
  int8_t active = -1; // -1 indica que nenhum banco está montado.
  uint8_t target = 0;
  uint16_t sequence = 0; // Número da gravação no banco ativo; volta a zero após 65535.
  uint16_t nextSequence = 0;
  uint16_t offset = 0; // Próximo byte a copiar, gravar ou conferir na etapa atual.
  Phase phase = IDLE; // IDLE indica que não há gravação em andamento.
  bool completed = false; // true indica que o resultado da gravação já pode ser enviado.
  bool formatting = false; // true apaga os dados; false altera apenas um bloco.
  uint8_t modifiedBlock = 0;
  int32_t result = STATUS_OK;

  uint16_t read16(uint16_t address) const {
    return uint16_t(EEPROM.read(address)) | (uint16_t(EEPROM.read(address + 1)) << 8);
  }

  bool valid(uint8_t bank) const {
    uint16_t base = uint16_t(bank) * 512;
    // 0xA5 marca um banco utilizável; 'C' e 'B' identificam o formato; 1 é sua versão.
    return EEPROM.read(base) == 0xA5 && EEPROM.read(base + 1) == 'C' &&
           EEPROM.read(base + 2) == 'B' && EEPROM.read(base + 3) == 1;
  }

  void mount() {
    active = -1;
    sequence = 0;
    bool a = valid(0), b = valid(1);
    if (a && b) {
      sequence = read16(516); // 516 = início do banco 1 (512) + posição do número da gravação (4).
      uint16_t delta = uint16_t(read16(516) - read16(4));
      // Diferença de 32768 (0x8000): a volta do contador impede saber qual gravação é mais recente.
      if (delta == 0x8000) return;
      if (delta == 0) { // Mesmo número de gravação exige dados iguais nos dois bancos.
        for (uint16_t i = 8; i < 456; ++i)
          if (EEPROM.read(i) != EEPROM.read(512 + i)) return;
      }
      active = (delta != 0 && delta < 0x8000) ? 1 : 0; // Seleciona o banco mais novo, considerando a volta da sequência a zero.
    } else if (a || b) active = b ? 1 : 0;
    if (active >= 0) sequence = read16(uint16_t(active) * 512 + 4);
  }

  bool busy() const { return phase != IDLE; }

  uint8_t expected(uint16_t index) const {
    switch (index) {
      case 0: return 0xA5;
      case 1: return 'C';
      case 2: return 'B';
      case 3: return 1;
      case 4: return uint8_t(nextSequence);
      case 5: return uint8_t(nextSequence >> 8);
      case 6: case 7: return 0; // Opções reservadas para adições futuras
      default: return image[index - 8];
    }
  }

  void start(bool format, uint8_t block, const uint8_t *data) {
    target = active < 0 ? 0 : uint8_t(1 - active); // Grava no outro banco e preserva a cópia atual.
    nextSequence = uint16_t(sequence + 1);
    formatting = format;
    modifiedBlock = block;
    if (!format) memcpy(image + uint16_t(block) * 64, data, 64);
    offset = 0;
    completed = false;
    phase = SNAPSHOT;
  }

  void finish(int32_t status) {
    result = status;
    completed = true;
    phase = IDLE; // Sem gravação em andamento.
  }

  void step() {
    if (!busy() || !eeprom_is_ready()) return;
    uint16_t base = uint16_t(target) * 512;
    switch (phase) {
      case SNAPSHOT: // Prepara a cópia dos dados em memória.
        // Copia até 8 bytes por passo para continuar atendendo o SPI e o terminal.
        for (uint8_t i = 0; i < 8 && offset < PAYLOAD_SIZE; ++i, ++offset) {
          if (formatting) image[offset] = 0;
          else if (offset / 64 != modifiedBlock) // Preserva os outros blocos de 64 bytes.
            image[offset] = EEPROM.read(uint16_t(active) * 512 + 8 + offset);
        }
        if (offset == PAYLOAD_SIZE) phase = INVALIDATE;
        break;
      case INVALIDATE: // Retira a validade do banco que será gravado.
        EEPROM.update(base, 0);
        phase = CHECK_INVALID;
        break;
      case CHECK_INVALID: // Confirma que o banco foi invalidado.
        if (EEPROM.read(base) != 0) { finish(STATUS_EIO); break; } // Zero marca o banco como inválido durante a gravação.
        offset = 1;
        phase = BODY;
        break;
      case BODY: // Grava cabeçalho e dados.
        EEPROM.update(base + offset, expected(offset));
        if (++offset == 456) { offset = 1; phase = VERIFY; } // Cabeçalho de 8 bytes + 448 bytes de dados.
        break;
      case VERIFY:
        // Confere os bytes 1..455, até 8 por passo; publica a validade no byte 0 depois.
        for (uint8_t i = 0; i < 8 && offset < 456; ++i, ++offset) {
          if (EEPROM.read(base + offset) != expected(offset)) { finish(STATUS_EIO); return; }
        }
        if (offset == 456) phase = PUBLISH;
        break;
      case PUBLISH: // Marca o novo banco como válido.
        EEPROM.update(base, 0xA5);
        phase = CONFIRM;
        break;
      case CONFIRM: // Confirma a validade antes de trocar o banco ativo.
        if (EEPROM.read(base) != 0xA5) { finish(STATUS_EIO); break; }
        active = int8_t(target);
        sequence = nextSequence;
        finish(STATUS_OK);
        break;
      default: break;
    }
  }
};

struct Reply {
  uint8_t state = 0; // 0 livre, 1 reservada para uma requisição, 2 na fila de envio.
  uint8_t op = 0; // Operação à qual esta resposta pertence.
  uint8_t pid = 0; // Identificador do processo que receberá a resposta.
  uint8_t token = 0; // Identificador da requisição; distingue pedidos do mesmo processo.
  int32_t status = STATUS_OK;
  uint32_t value = 0;
  union {
    uint8_t data[64];
    uint32_t words[32];
  };
};

struct PendingInput {
  uint8_t op;
  uint8_t pid;
  uint8_t token;
  bool prompted; // true indica que o aviso de entrada numérica já foi exibido.
};

struct Device {
  Disk disk;
  Reply replies[4];
  PendingInput inputs[4];
  uint8_t ready[4]; // Índices das respostas prontas, na ordem de envio.
  uint8_t readyHead = 0;
  uint8_t readyCount = 0;
  uint8_t inputHead = 0; // Posição do pedido que receberá a próxima linha digitada.
  uint8_t inputCount = 0;
  int8_t sending = -1; // Índice da resposta em envio; -1 indica que não há nenhuma.
  int8_t diskReply = -1; // Índice da resposta que aguarda o disco; -1 indica que não há nenhuma.
  uint8_t sendIndex = 0;
  uint8_t op = 0; // Operação em recepção; 0 indica espera pelo próximo cabeçalho.
  uint8_t pid = 0;
  uint8_t token = 0;
  uint8_t writeCount = 0;
  uint32_t argument = 0;
  uint8_t writeData[64]; // Bloco ou texto recebido; não altera a EEPROM antes da validação.
  bool needArgument = false; // true indica que a próxima palavra será o argumento da operação.
  bool badByte = false; // true indica algum valor recebido fora do intervalo 0..255.
  bool txBusy = false; // true mantém a palavra de resposta até a confirmação da FPGA.
  bool txSequence = false; // Sequência (0 ou 1) da palavra enviada; alterna a cada nova palavra.
  bool lastReceived = false; // Sequência da última palavra aceita da FPGA; evita duplicatas.
  uint32_t txWord = 0;
  uint32_t lastPoll = 0; // Instante da última consulta SPI, em microssegundos.
  uint32_t lastValidFrame = 0; // Instante do último quadro SPI válido, em microssegundos.
  bool handshakeReceived = false; // true indica que a FPGA já confirmou uma palavra enviada.
  bool handshakeReported = false; // true indica que a mensagem dessa confirmação já foi exibida.
  bool linkWarning = false; // true indica que a falta de quadros válidos já foi avisada.
  uint32_t magnitude = 0; // Número digitado sem o sinal; permite conferir o limite antes da conversão.
  bool negative = false;
  bool signSeen = false;
  bool digits = false;
  bool trailing = false; // true indica espaço após o número ou sinal; rejeita outros dígitos depois.
  bool invalidLine = false; // true indica erro na linha; continua lendo até seu fim.
  bool discardLine = false; // true descarta uma linha que começou sem pedido de entrada.
  bool swallowLF = false; // true ignora o LF após CR para não tratar CRLF como duas linhas.
  int8_t lineReply = -1; // -1 indica que a linha ainda não possui resposta reservada.
  uint8_t lineLength = 0;

  int8_t freeReply() const {
    // Estado 0 indica posição livre; -1 indica que as quatro posições estão ocupadas ou reservadas.
    for (uint8_t i = 0; i < 4; ++i) if (replies[i].state == 0) return i;
    return -1;
  }

  void prepare(int8_t slot, uint8_t requestOp, uint8_t requestPid, uint8_t requestToken) {
    Reply &r = replies[slot];
    r.state = 1; // Reserva a resposta para esta requisição.
    r.op = requestOp;
    r.pid = requestPid;
    r.token = requestToken;
    r.status = STATUS_OK;
    r.value = 0;
  }

  void enqueue(int8_t slot) {
    replies[slot].state = 2; // A resposta está pronta para entrar na fila de envio.
    ready[(readyHead + readyCount) % 4] = uint8_t(slot);
    ++readyCount;
  }

  bool inputRequest(uint8_t requestOp, uint8_t requestPid, uint8_t requestToken,
                    uint8_t promptLength = 0) {
    bool duplicate = false;
    for (uint8_t i = 0; i < inputCount; ++i)
      duplicate |= inputs[(inputHead + i) % 4].pid == requestPid;
    // Até quatro entradas pendentes; o prompt exige fila vazia para identificar seu destinatário.
    if (!duplicate && inputCount < 4 && (requestOp != OP_READLINE_PROMPT || inputCount == 0)) {
      if (requestOp == OP_READLINE_PROMPT && Serial.availableForWrite() < promptLength) return false;
      PendingInput &p = inputs[(inputHead + inputCount++) % 4];
      p.op = requestOp;
      p.pid = requestPid;
      p.token = requestToken;
      p.prompted = false;
      // Define o destinatário da entrada antes de exibir o prompt.
      if (requestOp == OP_READLINE_PROMPT) Serial.write(writeData, promptLength);
      return true;
    }
    int8_t slot = freeReply();
    if (slot < 0) return false;
    prepare(slot, requestOp, requestPid, requestToken);
    replies[slot].status = STATUS_EBUSY;
    enqueue(slot);
    return true;
  }

  bool execute(uint32_t arg) {
    // Textos e prompts aceitam até 32 bytes.
    if (op == OP_READLINE_PROMPT && arg <= 32 && !badByte)
      return inputRequest(op, pid, token, uint8_t(arg));
    int8_t slot = freeReply();
    if (slot < 0) return false;
    if (op == OP_OUTPUT && Serial.availableForWrite() < 48) return false; // Exige espaço para uma linha completa de saída numérica.
    bool validText = op == OP_WRITETEXT && arg <= 32 && !badByte; // O tamanho deve caber nos 32 bytes de texto.
    if (validText && Serial.availableForWrite() < int(arg)) return false;
    prepare(slot, op, pid, token);
    Reply &r = replies[slot];
    if (op == OP_CONSOLE_INFO) {
      r.value = 3;
    } else if (op == OP_CODE || op == OP_HEADER || op == OP_DATA) {
      // Cada imagem tem 512 palavras de código ou 64 de dados; OP_HEADER recebe seu índice.
      uint32_t program = op == OP_HEADER ? arg : arg / (op == OP_CODE ? 512 : 64);
      uint16_t offset = op == OP_HEADER ? 0 : uint16_t(arg % (op == OP_CODE ? 512 : 64));
      // O índice deve existir no catálogo; a posição deve ser múltipla de 32 palavras.
      if (program >= NativeCatalog::COUNT || offset % 32) r.status = STATUS_EINVAL;
      else for (uint8_t i = 0; i < 32; ++i)
        r.words[i] = NativeCatalog::read(uint8_t(program), op, offset + i);
    } else if (op == OP_OUTPUT) {
      Serial.print(F("OUTPUT pid=")); Serial.print(pid);
      Serial.print(F(" token=")); Serial.print(token);
      Serial.print(F(" value=")); Serial.println(int32_t(arg));
    } else if (op == OP_WRITETEXT) {
      if (!validText) r.status = STATUS_EINVAL;
      else Serial.write(writeData, uint8_t(arg));
    } else if (op == OP_READBLOCK || op == OP_WRITEBLOCK || op == OP_FORMAT) {
      // Blocos válidos da EEPROM: 0..6; cada valor gravado deve caber em um byte.
      if ((op != OP_FORMAT && arg >= 7) || (op == OP_WRITEBLOCK && badByte)) r.status = STATUS_EINVAL;
      else if (disk.busy()) r.status = STATUS_EBUSY;
      else if (op != OP_FORMAT && disk.active < 0) r.status = STATUS_EIO;
      else if (op == OP_READBLOCK) {
        uint16_t base = uint16_t(disk.active) * 512 + 8 + uint16_t(arg) * 64;
        for (uint8_t i = 0; i < 64; ++i) r.data[i] = EEPROM.read(base + i);
      } else {
        disk.start(op == OP_FORMAT, uint8_t(arg), writeData);
        diskReply = slot; // Esta resposta aguarda a conclusão da gravação.
        return true;
      }
    } else r.status = STATUS_EINVAL;
    enqueue(slot);
    return true;
  }

  bool receive(uint32_t word) {
    if (op == 0) {
      // Cabeçalho da requisição: byte fixo 0xC0, operação, PID e token (um byte por campo).
      if ((word & 0xFF000000UL) != 0xC0000000UL) return true;
      uint8_t requestOp = uint8_t(word >> 16);
      uint8_t requestPid = uint8_t(word >> 8), requestToken = uint8_t(word);
      if (requestOp == OP_INPUT || requestOp == OP_READLINE)
        return inputRequest(requestOp, requestPid, requestToken);
      op = requestOp;
      pid = requestPid;
      token = requestToken;
      writeCount = 0;
      badByte = false;
      needArgument = op == OP_OUTPUT || op == OP_READBLOCK || op == OP_WRITEBLOCK ||
                     op == OP_WRITETEXT || op == OP_READLINE_PROMPT ||
                     op == OP_CODE || op == OP_HEADER || op == OP_DATA;
      if (needArgument) return true;
      bool accepted = execute(0);
      op = 0;
      return accepted;
    }
    if (needArgument) {
      if (op == OP_WRITEBLOCK || op == OP_WRITETEXT || op == OP_READLINE_PROMPT) {
        argument = word; needArgument = false; return true;
      }
      if (!execute(word)) return false;
      op = 0;
      return true;
    }
    writeData[writeCount] = uint8_t(word);
    badByte |= word > 255; // Cada valor deve caber em um byte sem sinal (0..255).
    uint8_t payloadWords = op == OP_WRITEBLOCK ? 64 : 32;
    if (writeCount < payloadWords - 1) { ++writeCount; return true; } // Recebe todas as 64 palavras do bloco ou 32 do texto.
    if (!execute(argument)) return false;
    op = 0;
    return true;
  }

  void offerReplyWord() {
    if (txBusy) return;
    if (sending < 0) {
      if (!readyCount) return;
      sending = int8_t(ready[readyHead]);
      readyHead = (readyHead + 1) % 4;
      --readyCount;
      sendIndex = 0;
    }
    Reply &r = replies[sending];
    if (sendIndex == 0) // Cabeçalho da resposta: byte fixo 0xD0, operação, PID e token.
      txWord = 0xD0000000UL | (uint32_t(r.op) << 16) | (uint32_t(r.pid) << 8) | r.token;
    else if (sendIndex == 1) txWord = uint32_t(r.status); // Segunda palavra: resultado da operação; os dados vêm depois.
    else if (r.op == OP_CODE || r.op == OP_HEADER || r.op == OP_DATA)
      txWord = r.words[sendIndex - 2];
    else txWord = r.op == OP_INPUT || r.op == OP_CONSOLE_INFO ? r.value : r.data[sendIndex - 2];
    // Resposta: cabeçalho + resultado + dados (1 valor, 32 palavras do catálogo ou 64 bytes).
    uint8_t length = r.status == STATUS_OK ? (r.op == OP_INPUT || r.op == OP_CONSOLE_INFO ? 3 :
                    (r.op == OP_CODE || r.op == OP_HEADER || r.op == OP_DATA ? 34 :
                    (r.op == OP_READBLOCK || r.op == OP_READLINE || r.op == OP_READLINE_PROMPT ? 66 : 2))) : 2;
    if (++sendIndex == length) { r.state = 0; sending = -1; } // Libera a resposta após preparar sua última palavra.
    txSequence = !txSequence;
    txBusy = true; // A palavra está pendente até a confirmação da FPGA.
  }

  void buildFrame(uint8_t *frame) const {
    // 0xA5 e 0x5A são a assinatura que identifica o quadro SPI; flags indicam dados e confirmações.
    // Depois vêm quatro bytes da palavra, do menos ao mais significativo, e um byte reservado.
    frame[0] = 0xA5; frame[1] = 0x5A;
    frame[2] = (txBusy ? 1 : 0) | (lastReceived ? 2 : 0) | (txSequence ? 4 : 0);
    for (uint8_t i = 0; i < 4; ++i) frame[3 + i] = uint8_t(txWord >> (8 * i));
    frame[7] = 0; // Opções reservadas para adições futuras
  }

  void acceptFrame(const uint8_t *frame) {
    // Exige a assinatura inicial 0xA5 0x5A; 0xF8 rejeita flags nos bits não usados (3..7).
    if (frame[0] != 0xA5 || frame[1] != 0x5A || (frame[2] & 0xF8)) return;
    lastValidFrame = micros();
    // ACK é a confirmação da FPGA: o bit 1 deve repetir a sequência da palavra enviada.
    if (txBusy && bool(frame[2] & 2) == txSequence) {
      txBusy = false;
      handshakeReceived = true;
    }
    bool sequence = bool(frame[2] & 4); // Bit 2: sequência do remetente.
    if ((frame[2] & 1) && sequence != lastReceived) { // Bit 0: palavra válida; ignora sequências já recebidas.
      uint32_t word = 0;
      // Monta a palavra de 32 bits, do byte menos significativo ao mais significativo.
      for (uint8_t i = 0; i < 4; ++i) word |= uint32_t(frame[3 + i]) << (8 * i);
      if (receive(word)) lastReceived = sequence; // Só confirma a palavra à FPGA quando consegue aceitá-la.
    }
  }

  void poll() {
    uint32_t now = micros();
    if (uint32_t(now - lastPoll) < 1000) return; // Consulta a cada 1000 microssegundos (1 ms).
    lastPoll = now;
    uint8_t outgoing[8], incoming[8];
    buildFrame(outgoing);
    SPI.beginTransaction(SPISettings(125000, MSBFIRST, SPI_MODE0));
    digitalWrite(CS_PIN, LOW);
    delayMicroseconds(2);
    for (uint8_t i = 0; i < 8; ++i) incoming[i] = SPI.transfer(outgoing[i]); // Quadro SPI fixo de 8 bytes.
    digitalWrite(CS_PIN, HIGH);
    SPI.endTransaction();
    acceptFrame(incoming);
  }

  void resetLine() {
    magnitude = 0;
    lineReply = -1;
    lineLength = 0;
    negative = signSeen = digits = trailing = invalidLine = false;
  }

  void status() {
    if (Serial.availableForWrite() < 24) return; // Exige espaço para uma linha de diagnóstico sem bloquear.
    if (uint32_t(micros() - lastValidFrame) >= 2000000UL) { // Avisa após 2 segundos sem quadro válido.
      if (!linkWarning) {
        Serial.println(F("WARN SPI_NO_VALID"));
        linkWarning = true;
      }
    } else if (linkWarning) {
      Serial.println(F("INFO SPI_RECOVERED"));
      linkWarning = false;
    } else if (handshakeReceived && !handshakeReported) {
      Serial.println(F("INFO SPI_HANDSHAKE"));
      handshakeReported = true;
    }
  }

  void terminal() {
    // Exige 48 bytes livres na UART antes de exibir o pedido de entrada numérica.
    if (inputCount && inputs[inputHead].op == OP_INPUT &&
        !inputs[inputHead].prompted && Serial.availableForWrite() >= 48) {
      Serial.print(F("INPUT pid=")); Serial.print(inputs[inputHead].pid);
      Serial.print(F(" token=")); Serial.println(inputs[inputHead].token);
      inputs[inputHead].prompted = true;
    }
    for (uint8_t budget = 0; budget < 16 && Serial.available(); ++budget) { // Lê até 16 bytes de entrada por passo.
      char c = char(Serial.peek());
      if (swallowLF) { swallowLF = false; if (c == '\n') { Serial.read(); continue; } }
      bool end = c == '\r' || c == '\n';
      bool text = inputCount && (inputs[inputHead].op == OP_READLINE ||
                                inputs[inputHead].op == OP_READLINE_PROMPT);
      // Aceita TAB ou ASCII imprimível (32..126); reserva o byte 63 para o zero final.
      bool echoByte = text && !end && !invalidLine && lineLength < 63 &&
                      (c == '\t' || (uint8_t(c) >= 32 && uint8_t(c) <= 126));
      // Eco é repetir no terminal o que foi digitado: 2 bytes para a quebra de linha CRLF ou 1 por caractere aceito.
      if (text && !discardLine &&
          Serial.availableForWrite() < (end ? 2 : (echoByte ? 1 : 0))) return;
      if (inputCount && !discardLine) {
        if (text && lineReply < 0) {
          lineReply = freeReply();
          if (lineReply < 0) return; // Preserva a entrada até haver memória livre para a resposta.
          prepare(lineReply, inputs[inputHead].op, inputs[inputHead].pid, inputs[inputHead].token);
          memset(replies[lineReply].data, 0, sizeof(replies[lineReply].data));
        }
        if (!text && end && freeReply() < 0) return; // Preserva o número recebido até haver uma posição livre para a resposta.
      }
      Serial.read();
      if (!inputCount || discardLine) {
        discardLine = !end;
        if (end) { resetLine(); swallowLF = c == '\r'; }
        continue;
      }
      if (end) {
        if (text) {
          const uint8_t newline[2] = {'\r', '\n'};
          Serial.write(newline, 2);
        }
        int8_t slot = text ? lineReply : freeReply();
        if (!text) prepare(slot, OP_INPUT, inputs[inputHead].pid, inputs[inputHead].token);
        replies[slot].status = invalidLine || (!text && !digits) ? STATUS_EINVAL : STATUS_OK;
        replies[slot].value = negative ? uint32_t(0) - magnitude : magnitude;
        enqueue(slot);
        inputHead = (inputHead + 1) % 4;
        --inputCount;
        resetLine();
        swallowLF = c == '\r';
      } else if (text) {
        // Limite do texto: 63 bytes; aceita TAB ou ASCII imprimível (32..126).
        if ((c != '\t' && (uint8_t(c) < 32 || uint8_t(c) > 126)) || lineLength >= 63)
          invalidLine = true;
        else if (!invalidLine) {
          replies[lineReply].data[lineLength++] = uint8_t(c);
          uint8_t byte = uint8_t(c);
          Serial.write(&byte, 1);
        }
      } else if (c == ' ' || c == '\t') {
        if (digits || signSeen) trailing = true;
      } else if ((c == '-' || c == '+') && !signSeen && !digits && !trailing) {
        signSeen = true;
        negative = c == '-';
      } else if (c >= '0' && c <= '9' && !trailing) { // Aceita apenas dígitos decimais.
        uint8_t digit = uint8_t(c - '0');
        uint32_t limit = negative ? 2147483648UL : 2147483647UL; // Limites do inteiro com sinal: -2147483648 a 2147483647.
        if (magnitude > (limit - digit) / 10) invalidLine = true; // Rejeita o estouro antes de multiplicar por 10.
        else magnitude = magnitude * 10 + digit;
        digits = true;
      } else invalidLine = true;
    }
  }

  void begin() {
    pinMode(CS_PIN, OUTPUT);
    digitalWrite(CS_PIN, HIGH);
    Serial.begin(115200);
    Serial.println(F("BOOT preempt_os_io 115200"));
    SPI.begin();
    disk.mount();
    lastPoll = micros();
    lastValidFrame = lastPoll;
  }

  void step() {
    poll();
    disk.step();
    if (disk.completed && diskReply >= 0) {
      replies[diskReply].status = disk.result;
      enqueue(diskReply);
      diskReply = -1;
      disk.completed = false;
    }
    terminal();
    offerReplyWord();
    status();
  }
};

static_assert(sizeof(Reply::data) == 64, "READLINE requires 63 bytes and a NUL");
static_assert(sizeof(Reply::words) == 128, "Catalog replies require 32 native words");
static_assert(sizeof(Device::writeData) >= 32, "Text requests require 32 staged bytes");
static_assert(sizeof(Device) <= 1400, "Reserve SRAM for serial buffers and stack");
Device device;
}

void setup() { SoftwareOsIo::device.begin(); }
void loop() { SoftwareOsIo::device.step(); }
