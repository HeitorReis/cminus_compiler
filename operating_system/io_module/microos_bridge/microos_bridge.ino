#include <Arduino.h>
#include <SPI.h>
#include <string.h>

// UNO R3: CS=D10, MOSI=D11, MISO=D12, SCK=D13. D2..D5/legacy KEY
// wiring is unused. Use appropriate 5V/3.3V level conversion and common GND.
// USB is exclusively binary at 115200 baud: never print debug text here.
// Disk requests are serviced by the PC file backend via USB, not by this
// bridge. A future SD provider needs separate CS and SPI settings.
namespace {
constexpr uint8_t CS_FPGA = 10;
constexpr uint8_t MOSI_FPGA = 11;
constexpr uint8_t MISO_FPGA = 12;
constexpr uint8_t SCK_FPGA = 13;
constexpr uint8_t MAX_PAYLOAD = 48;
constexpr uint8_t MAX_FRAME = 8 + MAX_PAYLOAD;
constexpr uint8_t SPI_BYTES = 64;
constexpr unsigned long USB_GAP_MS = 100;
constexpr unsigned long RESPONSE_TIMEOUT_MS = 200;
constexpr unsigned long POLL_INTERVAL_MS = 2;
// Host timeout must exceed 200ms plus USB/serial latency (Python default:
// 500ms). Only one command is active and one USB frame may wait behind it.

// 184 bytes of fixed buffers, plus scalar state and Arduino's serial buffers.
// No heap, String, recursion, SD cache or unbounded request queue (UNO: 2KB).
uint8_t usbFrame[MAX_FRAME];
uint8_t spiTx[SPI_BYTES];
uint8_t spiRx[SPI_BYTES];
uint8_t usbUsed = 0;
bool usbReady = false;
bool waiting = false;
uint8_t expectedOpcode = 0;
uint8_t expectedSequence = 0;
unsigned long usbLastByte = 0;
unsigned long commandStarted = 0;
unsigned long lastTransaction = 0;

uint16_t crc16(const uint8_t *data, uint8_t size) {
  uint16_t crc = 0xFFFF;
  for (uint8_t i = 0; i < size; ++i) {
    crc ^= static_cast<uint16_t>(data[i]) << 8;
    for (uint8_t bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
    }
  }
  return crc;
}

void discardUsbByte() {
  --usbUsed;
  memmove(usbFrame, usbFrame + 1, usbUsed);
}

void decodeUsb() {
  while (usbUsed) {
    if (usbFrame[0] != 0xA5) {
      discardUsbByte();
      continue;
    }
    if (usbUsed < 2) return;
    if (usbFrame[1] != 0x5A) {
      discardUsbByte();
      continue;
    }
    if (usbUsed < 3) return;
    if (usbFrame[2] != 1) {
      discardUsbByte();
      continue;
    }
    if (usbUsed < 6) return;
    if (usbFrame[5] > MAX_PAYLOAD) {
      discardUsbByte();
      continue;
    }
    const uint8_t size = 8 + usbFrame[5];
    if (usbUsed < size) return;
    const uint16_t expected = static_cast<uint16_t>(usbFrame[size - 2]) |
                              (static_cast<uint16_t>(usbFrame[size - 1]) << 8);
    if (crc16(usbFrame + 2, size - 4) != expected) {
      discardUsbByte();
      continue;
    }
    // Retain just this frame; any bytes already following it stay queued.
    usbReady = true;
    return;
  }
}

void readUsb() {
  const unsigned long now = millis();
  // A plausible truncated frame cannot be distinguished from an embedded
  // sync in a payload. Expire it only after a gap; corrupt full frames slide
  // one byte to resync. Unsigned subtraction also handles millis() wrap.
  if (!usbReady && usbUsed && now - usbLastByte >= USB_GAP_MS) usbUsed = 0;
  uint8_t budget = SPI_BYTES;
  while (!usbReady && budget-- && Serial.available() > 0) {
    if (usbUsed == MAX_FRAME) discardUsbByte();
    usbFrame[usbUsed++] = static_cast<uint8_t>(Serial.read());
    usbLastByte = millis();
    decodeUsb();
  }
}

void makePoll() {
  memset(spiTx, 0, sizeof(spiTx));
  spiTx[0] = 0xA5;
  spiTx[1] = 0x5A;
  spiTx[2] = 1;
  // POLL always has opcode=0, sequence=0, length=0.
  const uint16_t crc = crc16(spiTx + 2, 4);
  spiTx[6] = static_cast<uint8_t>(crc);
  spiTx[7] = static_cast<uint8_t>(crc >> 8);
}

void transact() {
  SPI.beginTransaction(SPISettings(125000, MSBFIRST, SPI_MODE0));
  digitalWrite(CS_FPGA, LOW);
  // Four microseconds gives the CLOCK_50 synchronizer ample CS setup time.
  delayMicroseconds(4);
  for (uint8_t i = 0; i < SPI_BYTES; ++i) spiRx[i] = SPI.transfer(spiTx[i]);
  delayMicroseconds(4);
  digitalWrite(CS_FPGA, HIGH);
  SPI.endTransaction();
  lastTransaction = millis();
}

bool forwardResponse() {
  // One complete frame per 64-byte SPI transaction, then zero padding. Search
  // for sync after noise; never carry a truncated SPI frame across CS edges.
  for (uint8_t offset = 0; offset <= SPI_BYTES - 8; ++offset) {
    const uint8_t *frame = spiRx + offset;
    if (frame[0] != 0xA5 || frame[1] != 0x5A || frame[2] != 1 ||
        frame[5] > MAX_PAYLOAD) continue;
    const uint8_t size = 8 + frame[5];
    if (offset + size > SPI_BYTES) continue;
    const uint16_t expected = static_cast<uint16_t>(frame[size - 2]) |
                              (static_cast<uint16_t>(frame[size - 1]) << 8);
    if (crc16(frame + 2, size - 4) != expected) continue;
    const bool emptyPoll = frame[3] == 0 && frame[4] == 0 && frame[5] == 0;
    if (emptyPoll && expectedOpcode == 0) {
      Serial.write(frame, size);
      return true;
    }
    if (emptyPoll || frame[3] < 0x80) return false;
    if (frame[3] == 0xFF && frame[5] != 4) return false;
    // Forward stale replies so the host can diagnose wrong sequences if no
    // matching reply arrives; keep polling until our sequence is received.
    // Host checks opcode|0x80 and reports a matching but unexpected opcode.
    Serial.write(frame, size);
    // Do not search inside a CRC-valid frame's payload for another sync.
    return frame[4] == expectedSequence;
  }
  return false;
}
}  // namespace

void setup() {
  // Preload CS high BEFORE enabling its output driver or the SPI peripheral.
  digitalWrite(CS_FPGA, HIGH);
  pinMode(CS_FPGA, OUTPUT);
  pinMode(MOSI_FPGA, OUTPUT);
  pinMode(MISO_FPGA, INPUT);
  pinMode(SCK_FPGA, OUTPUT);
  SPI.begin();
  Serial.begin(115200);
}

void loop() {
  readUsb();
  if (waiting) {
    if (millis() - commandStarted >= RESPONSE_TIMEOUT_MS) {
      // Stay silent on timeout: the host retains the open connection and
      // retries the SAME command/sequence. FPGA must deduplicate mutations.
      waiting = false;
      return;
    }
    if (millis() - lastTransaction < POLL_INTERVAL_MS) return;
    makePoll();
    transact();
    if (forwardResponse()) waiting = false;
    return;
  }
  if (!usbReady) return;
  const uint8_t size = 8 + usbFrame[5];
  if (usbFrame[3] >= 0x7F) {
    // Host must send commands, never response/NACK opcodes.
    usbUsed -= size;
    memmove(usbFrame, usbFrame + size, usbUsed);
    usbReady = false;
    decodeUsb();
    return;
  }
  expectedOpcode = usbFrame[3];
  expectedSequence = usbFrame[4];
  memset(spiTx, 0, sizeof(spiTx));
  memcpy(spiTx, usbFrame, size);
  usbUsed -= size;
  memmove(usbFrame, usbFrame + size, usbUsed);
  usbReady = false;
  decodeUsb();
  waiting = true;
  commandStarted = millis();
  // Command responses are prepared for a LATER POLL. Ignore MISO here, which
  // may contain an old response; EVENT is retrieved only via host query 0x07.
  // Both branches return after transact(): at most one SPI transaction/loop.
  transact();
  if (expectedOpcode == 0 && forwardResponse()) waiting = false;
}
