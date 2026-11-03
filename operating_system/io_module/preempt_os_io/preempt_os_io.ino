#include <Arduino.h>
#include <SPI.h>
#include <EEPROM.h>
#include <avr/eeprom.h>
#include "catalog.h"

namespace SoftwareOsIo {
enum : uint8_t { OP_INPUT = 1, OP_OUTPUT = 2, OP_READBLOCK = 3, OP_WRITEBLOCK = 4, OP_FORMAT = 5,
                 OP_READLINE = 6, OP_WRITETEXT = 7, OP_CONSOLE_INFO = 8, OP_READLINE_PROMPT = 9,
                 OP_CODE = 10, OP_HEADER = 11, OP_DATA = 12 };
enum : int32_t { STATUS_OK = 0, STATUS_EIO = -5, STATUS_EBUSY = -16, STATUS_EINVAL = -22 };
const uint8_t CS_PIN = 10;
// Disable local terminal echo, or set this false when the terminal echoes input itself.
const bool ECHO_TEXT = true;
const uint16_t PAYLOAD_SIZE = 448;

uint8_t crc8(const uint8_t *bytes, uint8_t size) {
  uint8_t crc = 0;
  while (size--) {
    crc ^= *bytes++;
    for (uint8_t i = 0; i < 8; ++i)
      crc = (crc & 0x80) ? uint8_t((crc << 1) ^ 0x07) : uint8_t(crc << 1);
  }
  return crc;
}

uint16_t crc16Byte(uint16_t crc, uint8_t value) {
  crc ^= uint16_t(value) << 8;
  for (uint8_t i = 0; i < 8; ++i)
    crc = (crc & 0x8000) ? uint16_t((crc << 1) ^ 0x1021) : uint16_t(crc << 1);
  return crc;
}

struct Disk {
  enum Phase : uint8_t { IDLE, SNAPSHOT, INVALIDATE, CHECK_INVALID, BODY, VERIFY, PUBLISH, CONFIRM };
  uint8_t image[PAYLOAD_SIZE];
  int8_t active = -1;
  uint8_t target = 0;
  uint16_t sequence = 0, nextSequence = 0, checksum = 0, offset = 0;
  Phase phase = IDLE;
  bool completed = false, formatting = false;
  uint8_t modifiedBlock = 0;
  int32_t result = STATUS_OK;

  uint16_t read16(uint16_t address) const {
    return uint16_t(EEPROM.read(address)) | (uint16_t(EEPROM.read(address + 1)) << 8);
  }

  bool valid(uint8_t bank) const {
    uint16_t base = uint16_t(bank) * 512;
    if (EEPROM.read(base) != 0xA5 || EEPROM.read(base + 1) != 'C' ||
        EEPROM.read(base + 2) != 'B' || EEPROM.read(base + 3) != 1) return false;
    uint16_t crc = 0xFFFF;
    for (uint16_t i = 1; i < 456; ++i)
      if (i != 6 && i != 7) crc = crc16Byte(crc, EEPROM.read(base + i));
    return crc == read16(base + 6);
  }

  void mount() {
    active = -1;
    sequence = 0;
    bool a = valid(0), b = valid(1);
    if (a && b) {
      sequence = read16(516);
      uint16_t delta = uint16_t(read16(516) - read16(4));
      if (delta == 0x8000) return;
      if (delta == 0) {
        for (uint16_t i = 6; i < 456; ++i)
          if (EEPROM.read(i) != EEPROM.read(512 + i)) return;
      }
      active = (delta != 0 && delta < 0x8000) ? 1 : 0;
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
      case 6: return uint8_t(checksum);
      case 7: return uint8_t(checksum >> 8);
      default: return image[index - 8];
    }
  }

  void start(bool format, uint8_t block, const uint8_t *data) {
    target = active < 0 ? 0 : uint8_t(1 - active);
    nextSequence = uint16_t(sequence + 1);
    formatting = format;
    modifiedBlock = block;
    if (!format) memcpy(image + uint16_t(block) * 64, data, 64);
    checksum = 0xFFFF;
    for (uint8_t i = 1; i < 6; ++i) checksum = crc16Byte(checksum, expected(i));
    offset = 0;
    completed = false;
    phase = SNAPSHOT;
  }

  void finish(int32_t status) {
    result = status;
    completed = true;
    phase = IDLE;
  }

  void step() {
    if (!busy() || !eeprom_is_ready()) return;
    uint16_t base = uint16_t(target) * 512;
    switch (phase) {
      case SNAPSHOT:
        for (uint8_t i = 0; i < 8 && offset < PAYLOAD_SIZE; ++i, ++offset) {
          if (formatting) image[offset] = 0;
          else if (offset / 64 != modifiedBlock)
            image[offset] = EEPROM.read(uint16_t(active) * 512 + 8 + offset);
          checksum = crc16Byte(checksum, image[offset]);
        }
        if (offset == PAYLOAD_SIZE) phase = INVALIDATE;
        break;
      case INVALIDATE:
        EEPROM.update(base, 0);
        phase = CHECK_INVALID;
        break;
      case CHECK_INVALID:
        if (EEPROM.read(base) != 0) { finish(STATUS_EIO); break; }
        offset = 1;
        phase = BODY;
        break;
      case BODY:
        EEPROM.update(base + offset, expected(offset));
        if (++offset == 456) { offset = 1; phase = VERIFY; }
        break;
      case VERIFY:
        // Verify the complete snapshot before publishing its validity marker.
        for (uint8_t i = 0; i < 8 && offset < 456; ++i, ++offset) {
          if (EEPROM.read(base + offset) != expected(offset)) { finish(STATUS_EIO); return; }
        }
        if (offset == 456) phase = PUBLISH;
        break;
      case PUBLISH:
        EEPROM.update(base, 0xA5);
        phase = CONFIRM;
        break;
      case CONFIRM:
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
  uint8_t state = 0, op = 0, pid = 0, token = 0;
  int32_t status = STATUS_OK;
  uint32_t value = 0;
  union {
    uint8_t data[64];
    uint32_t words[32];
  };
};

struct PendingInput { uint8_t op, pid, token; bool prompted; };

enum LinkState : uint8_t { LINK_STARTING, LINK_OK, LINK_BAD, LINK_NO_VALID };

struct Device {
  Disk disk;
  Reply replies[4];
  PendingInput inputs[4];
  uint8_t ready[4], readyHead = 0, readyCount = 0;
  uint8_t inputHead = 0, inputCount = 0;
  int8_t sending = -1, diskReply = -1;
  uint8_t sendIndex = 0;
  uint8_t op = 0, pid = 0, token = 0, writeCount = 0;
  uint32_t argument = 0;
  uint8_t writeData[64];
  bool needArgument = false, badByte = false;
  bool txBusy = false, txSequence = false, lastReceived = false;
  uint32_t txWord = 0, lastPoll = 0;
  uint32_t lastStatus = 0;
  uint16_t goodFrames = 0, badFrames = 0;
  uint8_t lastRx0 = 0, lastRx1 = 0;
  LinkState reportedLink = LINK_STARTING;
  uint32_t magnitude = 0;
  bool negative = false, signSeen = false, digits = false, trailing = false;
  bool invalidLine = false, discardLine = false, swallowLF = false;
  int8_t lineReply = -1;
  uint8_t lineLength = 0;

  int8_t freeReply() const {
    for (uint8_t i = 0; i < 4; ++i) if (replies[i].state == 0) return i;
    return -1;
  }

  void prepare(int8_t slot, uint8_t requestOp, uint8_t requestPid, uint8_t requestToken) {
    Reply &r = replies[slot];
    r.state = 1;
    r.op = requestOp;
    r.pid = requestPid;
    r.token = requestToken;
    r.status = STATUS_OK;
    r.value = 0;
  }

  void enqueue(int8_t slot) {
    replies[slot].state = 2;
    ready[(readyHead + readyCount) % 4] = uint8_t(slot);
    ++readyCount;
  }

  bool inputRequest(uint8_t requestOp, uint8_t requestPid, uint8_t requestToken,
                    uint8_t promptLength = 0) {
    bool duplicate = false;
    for (uint8_t i = 0; i < inputCount; ++i)
      duplicate |= inputs[(inputHead + i) % 4].pid == requestPid;
    // Answer EBUSY rather than holding the word parser behind a human input.
    if (!duplicate && inputCount < 4 && (requestOp != OP_READLINE_PROMPT || inputCount == 0)) {
      if (requestOp == OP_READLINE_PROMPT && Serial.availableForWrite() < promptLength) return false;
      PendingInput &p = inputs[(inputHead + inputCount++) % 4];
      p.op = requestOp;
      p.pid = requestPid;
      p.token = requestToken;
      p.prompted = false;
      // Establish input ownership before even the first prompt byte is visible.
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
    if (op == OP_READLINE_PROMPT && arg <= 32 && !badByte)
      return inputRequest(op, pid, token, uint8_t(arg));
    int8_t slot = freeReply();
    if (slot < 0) return false;
    if (op == OP_OUTPUT && Serial.availableForWrite() < 48) return false;
    bool validText = op == OP_WRITETEXT && arg <= 32 && !badByte;
    if (validText && Serial.availableForWrite() < int(arg)) return false;
    prepare(slot, op, pid, token);
    Reply &r = replies[slot];
    if (op == OP_CONSOLE_INFO) {
      r.value = 3;
    } else if (op == OP_CODE || op == OP_HEADER || op == OP_DATA) {
      uint32_t program = op == OP_HEADER ? arg : arg / (op == OP_CODE ? 512 : 64);
      uint16_t offset = op == OP_HEADER ? 0 : uint16_t(arg % (op == OP_CODE ? 512 : 64));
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
      if ((op != OP_FORMAT && arg >= 7) || (op == OP_WRITEBLOCK && badByte)) r.status = STATUS_EINVAL;
      else if (disk.busy()) r.status = STATUS_EBUSY;
      else if (op != OP_FORMAT && disk.active < 0) r.status = STATUS_EIO;
      else if (op == OP_READBLOCK) {
        uint16_t base = uint16_t(disk.active) * 512 + 8 + uint16_t(arg) * 64;
        for (uint8_t i = 0; i < 64; ++i) r.data[i] = EEPROM.read(base + i);
      } else {
        disk.start(op == OP_FORMAT, uint8_t(arg), writeData);
        diskReply = slot;
        return true;
      }
    } else r.status = STATUS_EINVAL;
    enqueue(slot);
    return true;
  }

  bool receive(uint32_t word) {
    if (op == 0) {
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
    badByte |= word > 255;
    uint8_t payloadWords = op == OP_WRITEBLOCK ? 64 : 32;
    if (writeCount < payloadWords - 1) { ++writeCount; return true; }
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
    if (sendIndex == 0)
      txWord = 0xD0000000UL | (uint32_t(r.op) << 16) | (uint32_t(r.pid) << 8) | r.token;
    else if (sendIndex == 1) txWord = uint32_t(r.status);
    else if (r.op == OP_CODE || r.op == OP_HEADER || r.op == OP_DATA)
      txWord = r.words[sendIndex - 2];
    else txWord = r.op == OP_INPUT || r.op == OP_CONSOLE_INFO ? r.value : r.data[sendIndex - 2];
    uint8_t length = r.status == STATUS_OK ? (r.op == OP_INPUT || r.op == OP_CONSOLE_INFO ? 3 :
                    (r.op == OP_CODE || r.op == OP_HEADER || r.op == OP_DATA ? 34 :
                    (r.op == OP_READBLOCK || r.op == OP_READLINE || r.op == OP_READLINE_PROMPT ? 66 : 2))) : 2;
    if (++sendIndex == length) { r.state = 0; sending = -1; }
    txSequence = !txSequence;
    txBusy = true;
  }

  void buildFrame(uint8_t *frame) const {
    frame[0] = 0xA5; frame[1] = 0x5A;
    frame[2] = (txBusy ? 1 : 0) | (lastReceived ? 2 : 0) | (txSequence ? 4 : 0);
    for (uint8_t i = 0; i < 4; ++i) frame[3 + i] = uint8_t(txWord >> (8 * i));
    frame[7] = crc8(frame, 7);
  }

  void acceptFrame(const uint8_t *frame) {
    lastRx0 = frame[0];
    lastRx1 = frame[1];
    if (frame[0] != 0xA5 || frame[1] != 0x5A || (frame[2] & 0xF8) ||
        crc8(frame, 7) != frame[7]) {
      if (badFrames != 65535) ++badFrames;
      return;
    }
    if (goodFrames != 65535) ++goodFrames;
    if (txBusy && bool(frame[2] & 2) == txSequence) txBusy = false;
    bool sequence = bool(frame[2] & 4);
    if ((frame[2] & 1) && sequence != lastReceived) {
      uint32_t word = 0;
      for (uint8_t i = 0; i < 4; ++i) word |= uint32_t(frame[3 + i]) << (8 * i);
      if (receive(word)) lastReceived = sequence;
    }
  }

  void poll() {
    uint32_t now = micros();
    if (uint32_t(now - lastPoll) < 1000) return;
    lastPoll = now;
    uint8_t outgoing[8], incoming[8];
    buildFrame(outgoing);
    SPI.beginTransaction(SPISettings(125000, MSBFIRST, SPI_MODE0));
    digitalWrite(CS_PIN, LOW);
    delayMicroseconds(2);
    for (uint8_t i = 0; i < 8; ++i) incoming[i] = SPI.transfer(outgoing[i]);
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
    uint32_t now = micros();
    if (uint32_t(now - lastStatus) < 2000000UL) return;
    if (goodFrames || badFrames) {
      LinkState current = badFrames ? (goodFrames ? LINK_BAD : LINK_NO_VALID) : LINK_OK;
      bool report = current != reportedLink &&
                    (current != LINK_OK || reportedLink == LINK_BAD || reportedLink == LINK_NO_VALID);
      if (report && Serial.availableForWrite() < 48) return;
      if (report) {
        if (current == LINK_OK) Serial.println(F("INFO SPI_RECOVERED"));
        else {
          Serial.print(current == LINK_NO_VALID ? F("WARN SPI_NO_VALID bad=") : F("WARN SPI_BAD bad="));
          Serial.print(int32_t(badFrames));
          Serial.print(F(" rx=")); Serial.print(lastRx0);
          Serial.print(F(",")); Serial.println(lastRx1);
        }
      }
      reportedLink = current;
    }
    goodFrames = badFrames = 0;
    lastStatus = now;
  }

  void terminal() {
    if (inputCount && inputs[inputHead].op == OP_INPUT &&
        !inputs[inputHead].prompted && Serial.availableForWrite() >= 48) {
      Serial.print(F("INPUT pid=")); Serial.print(inputs[inputHead].pid);
      Serial.print(F(" token=")); Serial.println(inputs[inputHead].token);
      inputs[inputHead].prompted = true;
    }
    for (uint8_t budget = 0; budget < 16 && Serial.available(); ++budget) {
      char c = char(Serial.peek());
      if (swallowLF) { swallowLF = false; if (c == '\n') { Serial.read(); continue; } }
      bool end = c == '\r' || c == '\n';
      bool text = inputCount && (inputs[inputHead].op == OP_READLINE ||
                                inputs[inputHead].op == OP_READLINE_PROMPT);
      bool echoByte = text && !end && !invalidLine && lineLength < 63 &&
                      (c == '\t' || (uint8_t(c) >= 32 && uint8_t(c) <= 126));
      if (ECHO_TEXT && text && !discardLine &&
          Serial.availableForWrite() < (end ? 2 : (echoByte ? 1 : 0))) return;
      if (inputCount && !discardLine) {
        if (text && lineReply < 0) {
          lineReply = freeReply();
          if (lineReply < 0) return;
          prepare(lineReply, inputs[inputHead].op, inputs[inputHead].pid, inputs[inputHead].token);
          memset(replies[lineReply].data, 0, sizeof(replies[lineReply].data));
        }
        if (!text && end && freeReply() < 0) return;
      }
      Serial.read();
      if (!inputCount || discardLine) {
        discardLine = !end;
        if (end) { resetLine(); swallowLF = c == '\r'; }
        continue;
      }
      if (end) {
        if (ECHO_TEXT && text) {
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
        if ((c != '\t' && (uint8_t(c) < 32 || uint8_t(c) > 126)) || lineLength >= 63)
          invalidLine = true;
        else if (!invalidLine) {
          replies[lineReply].data[lineLength++] = uint8_t(c);
          if (ECHO_TEXT) {
            uint8_t byte = uint8_t(c);
            Serial.write(&byte, 1);
          }
        }
      } else if (c == ' ' || c == '\t') {
        if (digits || signSeen) trailing = true;
      } else if ((c == '-' || c == '+') && !signSeen && !digits && !trailing) {
        signSeen = true;
        negative = c == '-';
      } else if (c >= '0' && c <= '9' && !trailing) {
        uint8_t digit = uint8_t(c - '0');
        uint32_t limit = negative ? 2147483648UL : 2147483647UL;
        if (magnitude > (limit - digit) / 10) invalidLine = true;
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
    lastStatus = lastPoll;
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
} // namespace SoftwareOsIo

void setup() { SoftwareOsIo::device.begin(); }
void loop() { SoftwareOsIo::device.step(); }
