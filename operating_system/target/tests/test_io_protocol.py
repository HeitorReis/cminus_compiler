"""Execute the actual UNO sketch against generated host hardware shims.

No storage provider is implemented here: the 1024-byte array is a test double
for the UNO EEPROM. Requires g++, or Windows WSL Ubuntu with g++.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SKETCH = Path(__file__).resolve().parents[2] / "io_module/software_os_io/software_os_io.ino"

ARDUINO_H = r"""
#pragma once
#include <cstdint>
#include <cstring>
#include <string>
#include <deque>
#include <vector>
#include <array>
#include <iostream>
#include <stdexcept>
#include <algorithm>
#define F(x) x
#define INPUT 0
#define OUTPUT 1
#define LOW 0
#define HIGH 1
inline uint32_t clockMicros = 0;
inline uint32_t micros() { return clockMicros; }
inline void delayMicroseconds(unsigned n) { clockMicros += n; }
inline void pinMode(int, int) {}
inline std::vector<int> csEdges;
inline void digitalWrite(int pin, int value) {
  if (pin != 10) throw std::runtime_error("wrong CS pin");
  csEdges.push_back(value);
}
struct FakeSerial {
  std::deque<char> input;
  std::string output;
  int space = 63;
  unsigned baud = 0;
  unsigned writes = 0;
  void begin(unsigned n) { baud = n; }
  int availableForWrite() { return space; }
  int available() { return int(input.size()); }
  int peek() { return input.empty() ? -1 : uint8_t(input.front()); }
  int read() { int c = peek(); if (!input.empty()) input.pop_front(); return c; }
  size_t write(const uint8_t* bytes, size_t length) {
    if (length > size_t(space)) throw std::runtime_error("blocking serial write");
    output.append(reinterpret_cast<const char*>(bytes), length);
    space -= int(length); ++writes;
    return length;
  }
  void print(const char* s) { output += s; }
  void print(uint8_t n) { output += std::to_string(unsigned(n)); }
  void print(int32_t n) { output += std::to_string(n); }
  template<class T> void println(T n) { print(n); output += "\r\n"; }
  void feed(const std::string& s) { for (char c : s) input.push_back(c); }
};
inline FakeSerial Serial;
"""

EEPROM_H = r"""
#pragma once
#include <Arduino.h>
struct Write { int address; uint8_t before, after; };
struct FakeEEPROM {
  std::array<uint8_t, 1024> bytes;
  std::vector<Write> writes;
  int pending = -1, fault = -1;
  uint8_t value = 0;
  FakeEEPROM() { bytes.fill(255); }
  uint8_t read(int address) const {
    if (pending >= 0) throw std::runtime_error("blocking EEPROM read during programming");
    return bytes.at(address);
  }
  void update(int address, uint8_t v) {
    if (pending >= 0) throw std::runtime_error("blocking EEPROM update");
    if (bytes.at(address) == v) return;
    writes.push_back({address, bytes.at(address), v});
    pending = address; value = v;
  }
  void complete() {
    if (pending >= 0 && pending != fault) bytes.at(pending) = value;
    pending = -1;
  }
};
inline FakeEEPROM EEPROM;
"""

SPI_H = r"""
#pragma once
#include <Arduino.h>
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings {
  uint32_t hz; uint8_t order, mode;
  SPISettings(uint32_t h, uint8_t o, uint8_t m): hz(h), order(o), mode(m) {}
};
struct FakeSPI {
  std::array<uint8_t, 8> incoming{}, outgoing{};
  unsigned index = 0, polls = 0;
  void begin() {}
  void beginTransaction(SPISettings s) {
    if (s.hz != 125000 || s.order != MSBFIRST || s.mode != 0)
      throw std::runtime_error("SPI settings");
    index = 0; ++polls;
  }
  uint8_t transfer(uint8_t v) {
    outgoing.at(index) = v;
    return incoming.at(index++);
  }
  void endTransaction() { if (index != 8) throw std::runtime_error("frame length"); }
};
inline FakeSPI SPI;
"""

HARNESS = r"""
#include "sketch.ino"
using namespace SoftwareOsIo;
#define CHECK(c) do { if (!(c)) throw std::runtime_error( \
  std::string("line ") + std::to_string(__LINE__) + ": " #c); } while (0)
using Image = std::array<uint8_t, 1024>;
using Frame = std::array<uint8_t, 8>;

uint8_t referenceCrc(const uint8_t* b, unsigned n) {
  unsigned c = 0;
  for (unsigned i = 0; i < n; ++i) {
    c ^= unsigned(b[i]) << 0;
    for (unsigned bit = 0; bit < 8; ++bit) c = ((c << 1) ^ ((c & 128) ? 7 : 0)) & 255;
  }
  return uint8_t(c);
}
Frame frame(uint8_t flags, uint32_t word = 0) {
  Frame f{0xA5, 0x5A, flags, uint8_t(word), uint8_t(word >> 8),
          uint8_t(word >> 16), uint8_t(word >> 24), 0};
  f[7] = referenceCrc(f.data(), 7);
  return f;
}
uint32_t header(uint8_t op, uint8_t pid = 0, uint8_t token = 0) {
  return 0xC0000000u | (uint32_t(op) << 16) | (uint32_t(pid) << 8) | token;
}
uint32_t response(uint8_t op, uint8_t pid = 0, uint8_t token = 0) {
  return header(op, pid, token) ^ 0x10000000u;
}
void resetHardware() {
  EEPROM = FakeEEPROM(); Serial = FakeSerial(); SPI = FakeSPI();
  clockMicros = 0; csEdges.clear();
}
void request(Device& d, uint8_t op, uint8_t pid = 0, uint8_t token = 0,
             uint32_t arg = 0, const std::vector<uint32_t>& bytes = {}) {
  CHECK(d.receive(header(op, pid, token)));
  if (op == OP_OUTPUT || op == OP_READBLOCK || op == OP_WRITEBLOCK ||
      op == OP_WRITETEXT || op == OP_READLINE_PROMPT)
    CHECK(d.receive(arg));
  for (uint32_t b : bytes) CHECK(d.receive(b));
}
std::vector<uint32_t> drain(Device& d) {
  std::vector<uint32_t> out;
  for (unsigned budget = 0; budget < 1000; ++budget) {
    d.offerReplyWord();
    if (!d.txBusy) return out;
    out.push_back(d.txWord); d.txBusy = false;
  }
  throw std::runtime_error("reply did not drain");
}
void service(Device& d) { EEPROM.complete(); d.step(); }
void finish(Device& d) {
  for (unsigned n = 0; n < 2000 && d.disk.busy(); ++n) service(d);
  CHECK(!d.disk.busy()); CHECK(EEPROM.pending < 0);
}
void finishDisk(Disk& disk) {
  for (unsigned n = 0; n < 2000 && disk.busy(); ++n) {
    EEPROM.complete(); disk.step();
  }
  CHECK(!disk.busy()); CHECK(disk.result == STATUS_OK);
}
void formatDisk(Disk& d) { d.start(true, 0, nullptr); finishDisk(d); }
void writeDisk(Disk& d, uint8_t block, uint8_t value) {
  uint8_t bytes[64]; memset(bytes, value, sizeof(bytes));
  d.start(false, block, bytes); finishDisk(d);
}

void vectors() {
  const uint8_t sample[] = "123456789";
  CHECK(crc8(sample, 9) == 0xF4);
  uint16_t c = 0xFFFF;
  for (unsigned i = 0; i < 9; ++i) c = crc16Byte(c, sample[i]);
  CHECK(c == 0x29B1);
  Device d;
  Frame initial; d.buildFrame(initial.data());
  CHECK(initial == frame(0));
  CHECK(initial[7] == 0x74);
  d.txBusy = true; d.txSequence = true; d.lastReceived = true; d.txWord = 0x12345678;
  d.buildFrame(initial.data()); CHECK(initial == frame(7, 0x12345678));
  // Invalid frames must not process ACK or deliver a request.
  for (unsigned byte = 0; byte < 8; ++byte) for (unsigned bit = 0; bit < 8; ++bit) {
    Device x; x.txBusy = true; x.txSequence = true;
    Frame f = frame(7, header(OP_INPUT)); f[byte] ^= 1 << bit;
    x.acceptFrame(f.data()); CHECK(x.txBusy); CHECK(x.inputCount == 0); CHECK(!x.lastReceived);
  }
  Device x;
  for (uint8_t flags : {uint8_t(0x0D), uint8_t(0x15), uint8_t(0x85)}) {
    Frame f = frame(flags, header(OP_INPUT)); x.acceptFrame(f.data()); CHECK(!x.inputCount);
  }
  Frame valid = frame(5, header(OP_INPUT, 9, 7));
  x.acceptFrame(valid.data()); x.acceptFrame(valid.data());
  CHECK(x.inputCount == 1 && x.lastReceived);
}

struct Peer {
  std::vector<uint32_t> words, received;
  size_t index = 0;
  bool seq = false, ack = false, busy = false, space = true;
  Frame snapshot() {
    if (!busy && index < words.size()) { seq = !seq; busy = true; }
    return frame((busy ? 1 : 0) | (ack ? 2 : 0) | (seq ? 4 : 0), busy ? words[index] : 0);
  }
  void accept(const Frame& f) {
    if (f[0] != 0xA5 || f[1] != 0x5A || (f[2] & 0xF8) ||
        referenceCrc(f.data(), 7) != f[7]) return;
    if (busy && bool(f[2] & 2) == seq) { busy = false; ++index; }
    if (space && (f[2] & 1) && bool(f[2] & 4) != ack) {
      received.push_back(uint32_t(f[3]) | (uint32_t(f[4]) << 8) |
                         (uint32_t(f[5]) << 16) | (uint32_t(f[6]) << 24));
      ack = bool(f[2] & 4);
    }
  }
};
void duplex() {
  Device d; Peer p;
  for (unsigned i = 0; i < 100; ++i) {
    p.words.push_back(header(OP_OUTPUT, uint8_t(i % 4), uint8_t(i)));
    p.words.push_back(i * 37);
  }
  uint32_t random = 19;
  unsigned blocked = 0;
  for (unsigned tick = 0; tick < 10000; ++tick) {
    d.offerReplyWord();
    Frame a, b = p.snapshot(); d.buildFrame(a.data());
    p.space = tick > 300;
    random = random * 1664525u + 1013904223u;
    if (random % 7 == 0) a[random % 8] ^= 0x40;
    if (random % 11 == 0) b[(random >> 8) % 8] ^= 0x01;
    bool previousAck = d.lastReceived;
    d.acceptFrame(b.data()); p.accept(a);
    if (tick < 300 && previousAck == d.lastReceived && p.busy) ++blocked;
    if (p.index == p.words.size() && p.received.size() == 200 && !d.txBusy) break;
  }
  CHECK(blocked > 100); CHECK(p.index == 200); CHECK(p.received.size() == 200);
  std::string expected;
  for (unsigned i = 0; i < 100; ++i) {
    CHECK(p.received[2 * i] == response(OP_OUTPUT, uint8_t(i % 4), uint8_t(i)));
    CHECK(p.received[2 * i + 1] == 0);
    expected += "OUTPUT pid=" + std::to_string(i % 4) + " token=" +
                std::to_string(i) + " value=" + std::to_string(i * 37) + "\r\n";
  }
  CHECK(Serial.output == expected);
}

void dispatcher() {
  Device d; d.begin(); CHECK(Serial.baud == 115200);
  for (unsigned i = 0; i < 4; ++i) request(d, OP_INPUT, i, 20 + i);
  request(d, OP_INPUT, 0, 99); request(d, OP_INPUT, 4, 98);
  request(d, OP_READBLOCK, 3, 10, 0);
  request(d, OP_OUTPUT, 2, 11, 0x80000000u);
  CHECK((drain(d) == std::vector<uint32_t>{response(1,0,99), uint32_t(-16),
        response(1,4,98), uint32_t(-16), response(3,3,10), uint32_t(-5), response(2,2,11), 0}));
  CHECK(d.inputCount == 4);
  request(d, OP_FORMAT, 3, 12);
  request(d, OP_READBLOCK, 3, 13, 0);
  request(d, OP_OUTPUT, 1, 14, 42);
  CHECK((drain(d) == std::vector<uint32_t>{response(3,3,13), uint32_t(-16), response(2,1,14), 0}));
  finish(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(5,3,12), 0}));
  request(d, OP_READBLOCK, 3, 15, 0);
  auto read = drain(d); CHECK(read.size() == 66 && read[0] == response(3,3,15));
  for (size_t i = 1; i < read.size(); ++i) CHECK(read[i] == 0);
  Serial.feed("-2147483648\r\n2147483647\n+42\n2147483648\n");
  for (unsigned i = 0; i < 20; ++i) service(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(1,0,20), 0, 0x80000000u,
        response(1,1,21), 0, 0x7FFFFFFFu, response(1,2,22), 0, 42,
        response(1,3,23), uint32_t(-22)}));
  CHECK(!d.inputCount);
  CHECK(Serial.output.find("value=-2147483648") != std::string::npos);
}

void parser() {
  Device d;
  request(d, OP_FORMAT); finish(d); drain(d);
  std::vector<uint32_t> bytes(64);
  for (unsigned i = 0; i < 64; ++i) bytes[i] = i * 4;
  request(d, OP_WRITEBLOCK, 0, 1, 6, bytes); finish(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,1), 0}));
  request(d, OP_READBLOCK, 0, 2, 6);
  auto r = drain(d); CHECK(r.size() == 66);
  for (unsigned i = 0; i < 64; ++i) CHECK(r[i+2] == bytes[i]);
  Image saved = EEPROM.bytes;
  bytes[17] = 256;
  request(d, OP_WRITEBLOCK, 0, 3, 0, bytes);
  request(d, OP_READBLOCK, 0, 4, 7);
  request(d, 99, 0, 5);
  request(d, OP_OUTPUT, 0, 6, 42);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,3), uint32_t(-22),
    response(3,0,4), uint32_t(-22), response(99,0,5), uint32_t(-22), response(2,0,6), 0}));
  CHECK(EEPROM.bytes == saved);
  // Header-looking words remain data throughout a rejected WRITE.
  bytes.assign(64, 0xC0010101u);
  request(d, OP_WRITEBLOCK, 0, 7, 0xFFFFFFFFu, bytes);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,7), uint32_t(-22)}));
  CHECK(!d.inputCount);
  Serial.space = 0;
  CHECK(d.receive(header(OP_OUTPUT))); CHECK(!d.receive(77));
  CHECK(d.op == OP_OUTPUT);
  Serial.space = 63; CHECK(d.receive(77)); CHECK(drain(d).size() == 2);
  // Four completed replies exert backpressure without dropping the final word.
  for (unsigned i = 0; i < 4; ++i) request(d, OP_OUTPUT, 0, i, i);
  CHECK(d.receive(header(OP_WRITEBLOCK, 0, 8))); CHECK(d.receive(0));
  for (unsigned i = 0; i < 63; ++i) CHECK(d.receive(i));
  CHECK(!d.receive(63)); CHECK(!d.receive(63));
  drain(d); CHECK(d.receive(63)); finish(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,8), 0}));
}

void serialLines() {
  Device d;
  for (const std::string text : {"\n", "-\n", "1 2\n", "--2\n", "-2147483649\n",
                                  "99999999999999999999999999999999999999\n", "x\n", "+ 2\n"}) {
    request(d, OP_INPUT); Serial.feed(text);
    for (unsigned i = 0; i < 10; ++i) service(d);
    CHECK((drain(d) == std::vector<uint32_t>{response(1), uint32_t(-22)}));
  }
  Serial.feed("discard"); d.terminal();
  request(d, OP_INPUT); Serial.feed("tail\n  -0 \r\n");
  for (unsigned i = 0; i < 10; ++i) service(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(1), 0, 0}));
  for (unsigned i = 0; i < 4; ++i) request(d, OP_OUTPUT, 0, i, i);
  request(d, OP_INPUT, 9, 9); Serial.feed("42\n"); d.terminal();
  CHECK(d.inputCount == 1 && Serial.peek() == '\n');
  drain(d); service(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(1,9,9), 0, 42}));
}

std::vector<uint32_t> lineResponse(uint8_t pid, uint8_t token, const std::string& text,
                                   uint8_t op = OP_READLINE) {
  CHECK(text.size() <= 63);
  std::vector<uint32_t> out(66, 0);
  out[0] = response(op, pid, token);
  for (size_t i = 0; i < text.size(); ++i) out[i + 2] = uint8_t(text[i]);
  return out;
}
void readLines() {
  Device d;
  // All printable ASCII, tabs, empty lines, and the exact 63-byte limit.
  std::vector<std::string> lines{"", "ls /  file\tname", std::string(63, 'x')};
  for (unsigned first = 32; first < 127; first += 32) {
    std::string line;
    for (unsigned c = first; c < std::min(first + 32, 127u); ++c) line += char(c);
    lines.push_back(line);
  }
  for (const auto& line : lines) {
    request(d, OP_READLINE, 3, 17);
    Serial.feed(line + "\r\n");
    for (unsigned i = 0; i < 10; ++i) d.terminal();
    CHECK(drain(d) == lineResponse(3, 17, line));
    CHECK(!d.inputCount && Serial.input.empty());
    CHECK(Serial.output.empty());
  }
  // A CR completes once, including when its LF arrives after another request.
  request(d, OP_READLINE, 1, 20); Serial.feed("one\r"); d.terminal();
  CHECK(drain(d) == lineResponse(1, 20, "one"));
  request(d, OP_READLINE, 2, 21); Serial.feed("\ntwo\n"); d.terminal();
  CHECK(drain(d) == lineResponse(2, 21, "two"));
  request(d, OP_READLINE, 1, 22); request(d, OP_READLINE, 2, 23);
  Serial.feed("\n\r\n"); d.terminal();
  auto expected = lineResponse(1, 22, ""), second = lineResponse(2, 23, "");
  expected.insert(expected.end(), second.begin(), second.end());
  CHECK(drain(d) == expected);
  CHECK(Serial.output.empty());
}

void invalidReadLines() {
  Device d;
  std::vector<std::string> lines{std::string(64, 'x'), std::string(500, 'y')};
  for (unsigned c = 0; c < 256; ++c)
    if (c != '\t' && c != '\r' && c != '\n' && (c < 32 || c > 126))
      lines.push_back(std::string("before") + char(c) + "after");
  for (const auto& line : lines) {
    request(d, OP_READLINE, 1, 30); request(d, OP_READLINE, 2, 31);
    Serial.feed(line + "\r\nnext\n");
    for (unsigned i = 0; i < 40; ++i) d.terminal();
    std::vector<uint32_t> expected{response(OP_READLINE, 1, 30), uint32_t(STATUS_EINVAL)};
    auto next = lineResponse(2, 31, "next");
    expected.insert(expected.end(), next.begin(), next.end());
    CHECK(drain(d) == expected);
    CHECK(!d.inputCount && Serial.input.empty());
  }
  // A partial unsolicited line is discarded even if READLINE arrives midway.
  Serial.feed("unsolicited"); d.terminal();
  request(d, OP_READLINE, 1, 32); Serial.feed(" tail\nowned\n");
  d.terminal(); CHECK(drain(d) == lineResponse(1, 32, "owned"));
  CHECK(Serial.output.empty());
}

void mixedInputQueue() {
  Device d;
  request(d, OP_INPUT, 0, 40); request(d, OP_READLINE, 1, 41);
  request(d, OP_INPUT, 2, 42); request(d, OP_READLINE, 3, 43);
  CHECK(d.inputCount == 4);
  request(d, OP_READLINE, 0, 50); request(d, OP_INPUT, 1, 51);
  request(d, OP_READLINE, 4, 52);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE,0,50), uint32_t(STATUS_EBUSY),
    response(OP_INPUT,1,51), uint32_t(STATUS_EBUSY), response(OP_READLINE,4,52), uint32_t(STATUS_EBUSY)}));
  Serial.feed("-7\r\ntext\r\n+8\n\n");
  for (unsigned i = 0; i < 8; ++i) d.terminal();
  std::vector<uint32_t> expected{response(OP_INPUT,0,40), 0, uint32_t(-7)};
  auto text = lineResponse(1, 41, "text"), empty = lineResponse(3, 43, "");
  expected.insert(expected.end(), text.begin(), text.end());
  expected.insert(expected.end(), {response(OP_INPUT,2,42), 0, 8});
  expected.insert(expected.end(), empty.begin(), empty.end());
  CHECK(drain(d) == expected); CHECK(!d.inputCount);
  CHECK(Serial.output.find("INPUT pid=1") == std::string::npos);
  CHECK(Serial.output.find("INPUT pid=3") == std::string::npos);
  request(d, OP_READLINE, 0, 53); Serial.feed("again\n"); d.terminal();
  CHECK(drain(d) == lineResponse(0, 53, "again"));
}

void readLineBackpressure() {
  Device d;
  for (unsigned i = 0; i < 4; ++i) request(d, OP_OUTPUT, 0, i, i);
  request(d, OP_READLINE, 1, 60); Serial.feed("preserved\n"); d.terminal();
  CHECK(Serial.peek() == 'p' && d.inputCount == 1);
  CHECK(drain(d).size() == 8);
  // The active line owns its reply buffer while all other slots become full.
  Serial.input.clear(); Serial.feed("partial"); d.terminal();
  for (unsigned i = 0; i < 3; ++i) request(d, OP_OUTPUT, 0, i, i);
  CHECK(d.freeReply() < 0);
  Serial.space = 0; Serial.feed(" done\n"); d.terminal();
  auto expected = std::vector<uint32_t>{response(OP_OUTPUT,0,0), 0,
    response(OP_OUTPUT,0,1), 0, response(OP_OUTPUT,0,2), 0};
  auto text = lineResponse(1, 60, "partial done");
  expected.insert(expected.end(), text.begin(), text.end());
  CHECK(drain(d) == expected); CHECK(!d.inputCount);
  Serial.space = 63;
  // Sixteen UART bytes per pass bounds ingestion, even during an EEPROM job.
  request(d, OP_READLINE, 1, 61); Serial.feed(std::string(63, 'p') + "\n");
  request(d, OP_FORMAT, 2, 62);
  SPI.incoming = frame(0);
  for (unsigned i = 0; i < 4; ++i) {
    unsigned before = Serial.input.size(), polls = SPI.polls;
    clockMicros += 1000; service(d);
    CHECK(before - Serial.input.size() == 16);
    CHECK(SPI.polls == polls + 1);
    CHECK(d.disk.offset == (i + 1) * 8);
  }
  CHECK(drain(d) == lineResponse(1, 61, std::string(63, 'p')));
  finish(d); CHECK((drain(d) == std::vector<uint32_t>{response(OP_FORMAT,2,62), 0}));
  CHECK(Serial.output.find("INPUT pid=1") == std::string::npos);
}

void writeText() {
  Device d;
  const std::vector<uint32_t> bytes{0, 'l', 's', '\r', '\n', '\t', 255, 128, 27, ' '};
  for (unsigned length = 0; length <= 32; ++length) {
    std::vector<uint32_t> payload(32);
    std::string expected;
    for (unsigned i = 0; i < 32; ++i) {
      payload[i] = bytes[i % bytes.size()];
      if (i < length) expected += char(payload[i]);
    }
    Serial.space = length; Serial.output.clear();
    request(d, OP_WRITETEXT, 2, length, length, payload);
    CHECK(Serial.output == expected && Serial.space == 0);
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,2,length), 0}));
    CHECK(!d.op);
  }
  CHECK(Serial.writes == 33);
}

void invalidWriteText() {
  Device d;
  std::vector<std::pair<uint32_t, std::vector<uint32_t>>> cases;
  cases.push_back({33, std::vector<uint32_t>(32, 'x')});
  cases.push_back({0xFFFFFFFFu, std::vector<uint32_t>(32, header(OP_INPUT))});
  for (unsigned index : {0u, 15u, 31u}) {
    auto bytes = std::vector<uint32_t>(32, 'z'); bytes[index] = 256;
    cases.push_back({1, bytes}); // Invalid padding also rejects the whole write.
    cases.push_back({0, bytes});
    bytes[index] = 0xFFFFFFFFu; cases.push_back({32, bytes});
  }
  Serial.space = 0;
  for (const auto& c : cases) {
    CHECK(d.receive(header(OP_WRITETEXT, 1, 70))); CHECK(d.receive(c.first));
    for (unsigned i = 0; i < 31; ++i) CHECK(d.receive(c.second[i]));
    CHECK(drain(d).empty()); CHECK(Serial.output.empty());
    CHECK(d.receive(c.second[31]));
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,1,70), uint32_t(STATUS_EINVAL)}));
    CHECK(!d.op && !d.inputCount);
    request(d, OP_READLINE, 2, 71); Serial.feed("ok\n"); d.terminal();
    CHECK(drain(d) == lineResponse(2, 71, "ok"));
  }
  CHECK(Serial.output.empty() && Serial.writes == 0);
  // Even a rejected payload retries its last word when response slots are full.
  Serial.space = 63;
  for (unsigned i = 0; i < 4; ++i) request(d, OP_OUTPUT, 0, i, i);
  Serial.output.clear(); Serial.space = 0;
  CHECK(d.receive(header(OP_WRITETEXT, 1, 72))); CHECK(d.receive(33));
  for (unsigned i = 0; i < 31; ++i) CHECK(d.receive(header(OP_INPUT)));
  CHECK(!d.receive(header(OP_INPUT))); CHECK(!d.receive(header(OP_INPUT)));
  CHECK(drain(d).size() == 8); CHECK(d.receive(header(OP_INPUT)));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,1,72), uint32_t(STATUS_EINVAL)}));
  CHECK(Serial.output.empty() && !d.inputCount && Serial.writes == 0);
}

void writeTextRetries() {
  Device d;
  // UART backpressure holds the final word's sequence ACK, with SPI polling live.
  request(d, OP_READLINE, 3, 80);
  Serial.feed("concurrent\n");
  request(d, OP_FORMAT, 2, 81);
  CHECK(d.receive(header(OP_WRITETEXT, 1, 82))); CHECK(d.receive(32));
  for (unsigned i = 0; i < 31; ++i) CHECK(d.receive('a'));
  Serial.space = 31;
  SPI.incoming = frame(5, 'b');
  for (unsigned i = 0; i < 8; ++i) {
    unsigned polls = SPI.polls;
    clockMicros += 1000; service(d);
    CHECK(SPI.polls == polls + 1 && !d.lastReceived);
    CHECK(Serial.output.empty() && Serial.writes == 0);
    CHECK(d.op == OP_WRITETEXT && d.writeCount == 31);
  }
  CHECK(drain(d) == lineResponse(3, 80, "concurrent"));
  Serial.space = 32; clockMicros += 1000; service(d);
  CHECK(d.lastReceived && !d.op && Serial.writes == 1 && Serial.space == 0);
  CHECK(Serial.output == std::string(31, 'a') + 'b');
  for (unsigned i = 0; i < 8; ++i) { clockMicros += 1000; service(d); }
  CHECK(Serial.writes == 1); // Retransmitted final word is acknowledged only once.
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,1,82), 0}));
  finish(d); CHECK((drain(d) == std::vector<uint32_t>{response(OP_FORMAT,2,81), 0}));
  // Reply backpressure must also defer UART output until a status can be queued.
  Serial.space = 63;
  for (unsigned i = 0; i < 4; ++i) request(d, OP_OUTPUT, 0, i, i);
  Serial.output.clear();
  CHECK(d.receive(header(OP_WRITETEXT, 1, 83))); CHECK(d.receive(1));
  for (unsigned i = 0; i < 31; ++i) CHECK(d.receive('z'));
  CHECK(!d.receive(0)); CHECK(!d.receive(0)); CHECK(Serial.output.empty());
  CHECK(drain(d).size() == 8); CHECK(d.receive(0));
  CHECK(Serial.output == "z" && Serial.writes == 2);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,1,83), 0}));
}

void textDiskSnapshots() {
  Device d; formatDisk(d.disk); writeDisk(d.disk, 0, 7);
  request(d, OP_READBLOCK, 0, 90, 0);
  request(d, OP_WRITEBLOCK, 1, 91, 0, std::vector<uint32_t>(64, 19));
  request(d, OP_WRITETEXT, 2, 92, 32, std::vector<uint32_t>(32, 'x'));
  request(d, OP_READLINE, 3, 93); Serial.feed("snapshot\n"); d.terminal();
  CHECK(d.freeReply() < 0);
  finish(d);
  auto r = drain(d); CHECK(r.size() == 136);
  CHECK(r[0] == response(OP_READBLOCK,0,90) && r[1] == 0);
  for (unsigned i = 2; i < 66; ++i) CHECK(r[i] == 7);
  CHECK(r[66] == response(OP_WRITETEXT,2,92) && r[67] == 0);
  auto line = lineResponse(3, 93, "snapshot");
  CHECK(std::equal(line.begin(), line.end(), r.begin() + 68));
  CHECK(r[134] == response(OP_WRITEBLOCK,1,91) && r[135] == 0);
  request(d, OP_READBLOCK, 0, 94, 0); r = drain(d);
  CHECK(r.size() == 66 && r[1] == 0);
  for (unsigned i = 2; i < 66; ++i) CHECK(r[i] == 19);
  CHECK(Serial.output == std::string(32, 'x'));
}

void consoleInfo() {
  Device d;
  Image before = EEPROM.bytes;
  Serial.space = 0;
  request(d, OP_INPUT, 1, 100); request(d, OP_READLINE, 2, 101);
  for (unsigned i = 0; i < 4; ++i) request(d, OP_CONSOLE_INFO, 0, 110 + i);
  CHECK(!d.receive(header(OP_CONSOLE_INFO, 0, 114)));
  CHECK(!d.receive(header(OP_CONSOLE_INFO, 0, 114)));
  CHECK(!d.op && d.inputCount == 2);
  std::vector<uint32_t> expected;
  for (unsigned i = 0; i < 4; ++i)
    expected.insert(expected.end(), {response(OP_CONSOLE_INFO,0,110+i), 0, 2});
  CHECK(drain(d) == expected);
  CHECK(d.receive(header(OP_CONSOLE_INFO, 0, 114)));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_CONSOLE_INFO,0,114), 0, 2}));
  CHECK(Serial.output.empty() && Serial.writes == 0);
  CHECK(EEPROM.bytes == before && EEPROM.writes.empty() && !d.disk.busy());
  CHECK(d.inputCount == 2);
  // A repeated transport header must not enqueue a second version reply.
  Frame f = frame(5, header(OP_CONSOLE_INFO, 0, 115));
  d.acceptFrame(f.data()); d.acceptFrame(f.data());
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_CONSOLE_INFO,0,115), 0, 2}));
  CHECK(EEPROM.bytes == before && EEPROM.writes.empty());
}

void promptImmediateInput() {
  Device d;
  Image before = EEPROM.bytes;
  for (unsigned length = 0; length <= 32; ++length) {
    std::vector<uint32_t> prompt(32, 0);
    std::string expected;
    for (unsigned i = 0; i < length; ++i) {
      prompt[i] = (i * 37) % 256;
      expected += char(prompt[i]);
    }
    Serial.space = length; Serial.output.clear();
    request(d, OP_READLINE_PROMPT, 2, length, length, prompt);
    CHECK(Serial.output == expected && Serial.space == 0);
    CHECK(d.inputCount == 1 && drain(d).empty());
    // A user can send the command as soon as the prompt is visible.
    Serial.feed("ls\n"); d.terminal();
    CHECK(drain(d) == lineResponse(2, length, "ls", OP_READLINE_PROMPT));
    CHECK(!d.inputCount && Serial.input.empty());
    CHECK(Serial.output == expected);
  }
  Serial.space = 3; Serial.output.clear();
  auto prompt = std::vector<uint32_t>(32, 0);
  prompt[0] = '/'; prompt[1] = '$'; prompt[2] = ' ';
  request(d, OP_READLINE_PROMPT, 2, 130, 3, prompt);
  CHECK(Serial.output == "/$ ");
  Serial.feed("ls\n"); d.terminal();
  CHECK(drain(d) == lineResponse(2, 130, "ls", OP_READLINE_PROMPT));
  CHECK(Serial.output == "/$ ");
  CHECK(EEPROM.bytes == before && EEPROM.writes.empty());
}

void promptValidation() {
  Device d;
  Serial.space = 0;
  std::vector<std::pair<uint32_t, std::vector<uint32_t>>> cases{
    {33, std::vector<uint32_t>(32, 'x')},
    {0xFFFFFFFFu, std::vector<uint32_t>(32, header(OP_INPUT))}};
  for (unsigned index : {0u, 15u, 31u}) {
    auto bytes = std::vector<uint32_t>(32, 'x'); bytes[index] = 256;
    cases.push_back({0, bytes}); cases.push_back({1, bytes});
    bytes[index] = 0xFFFFFFFFu; cases.push_back({32, bytes});
  }
  for (const auto& c : cases) {
    CHECK(d.receive(header(OP_READLINE_PROMPT, 1, 131))); CHECK(d.receive(c.first));
    for (unsigned i = 0; i < 31; ++i) CHECK(d.receive(c.second[i]));
    CHECK(!d.inputCount && Serial.output.empty() && drain(d).empty());
    CHECK(d.receive(c.second[31]));
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE_PROMPT,1,131), uint32_t(STATUS_EINVAL)}));
    CHECK(!d.op && !d.inputCount && Serial.output.empty() && Serial.writes == 0);
    request(d, OP_CONSOLE_INFO, 2, 132);
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_CONSOLE_INFO,2,132), 0, 2}));
  }
  // Bad final words must retry without being mistaken for a request header.
  for (unsigned i = 0; i < 4; ++i) request(d, OP_CONSOLE_INFO, 0, i);
  CHECK(d.receive(header(OP_READLINE_PROMPT, 1, 133))); CHECK(d.receive(0));
  for (unsigned i = 0; i < 31; ++i) CHECK(d.receive(0));
  CHECK(!d.receive(header(OP_INPUT))); CHECK(!d.receive(header(OP_INPUT)));
  CHECK(!d.inputCount && Serial.output.empty()); CHECK(drain(d).size() == 12);
  CHECK(d.receive(header(OP_INPUT)));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE_PROMPT,1,133), uint32_t(STATUS_EINVAL)}));
  CHECK(!d.inputCount && Serial.writes == 0 && EEPROM.writes.empty());
}

void promptBackpressure() {
  Device d;
  request(d, OP_FORMAT, 0, 134);
  CHECK(d.receive(header(OP_READLINE_PROMPT, 2, 135))); CHECK(d.receive(3));
  CHECK(d.receive('/')); CHECK(d.receive('$')); CHECK(d.receive(' '));
  for (unsigned i = 3; i < 31; ++i) CHECK(d.receive(0));
  Serial.space = 2; SPI.incoming = frame(5, 0);
  for (unsigned i = 0; i < 8; ++i) {
    unsigned polls = SPI.polls;
    clockMicros += 1000; service(d);
    CHECK(SPI.polls == polls + 1 && !d.lastReceived);
    CHECK(!d.inputCount && d.lineReply < 0);
    CHECK(Serial.output.empty() && Serial.writes == 0);
    CHECK(d.op == OP_READLINE_PROMPT && d.writeCount == 31);
  }
  CHECK(d.disk.offset == 64 && drain(d).empty());
  Serial.space = 3; clockMicros += 1000; service(d);
  CHECK(d.lastReceived && !d.op && d.inputCount == 1);
  CHECK(Serial.output == "/$ " && Serial.space == 0 && Serial.writes == 1);
  Serial.feed("ls\n"); d.terminal();
  CHECK(drain(d) == lineResponse(2, 135, "ls", OP_READLINE_PROMPT));
  // A lost ACK causes retransmission, never another prompt or pending input.
  for (unsigned i = 0; i < 8; ++i) { clockMicros += 1000; service(d); }
  CHECK(!d.inputCount && Serial.output == "/$ " && Serial.writes == 1);
  finish(d); CHECK((drain(d) == std::vector<uint32_t>{response(OP_FORMAT,0,134), 0}));
  // A displayed prompt still owns input while the reply queue is full.
  Serial.space = 1;
  for (unsigned i = 0; i < 4; ++i) request(d, OP_CONSOLE_INFO, 0, i);
  request(d, OP_READLINE_PROMPT, 2, 136, 1, std::vector<uint32_t>(32, '>'));
  Serial.feed(std::string(63, 'x') + "\n"); d.terminal();
  CHECK(Serial.input.size() == 64 && d.inputCount == 1);
  CHECK(drain(d).size() == 12);
  for (unsigned i = 0; i < 4; ++i) d.terminal();
  CHECK(drain(d) == lineResponse(2, 136, std::string(63, 'x'), OP_READLINE_PROMPT));
  CHECK(Serial.output == "/$ >");
}

void promptInputFifo() {
  Device d;
  Serial.space = 0;
  request(d, OP_INPUT, 0, 140); request(d, OP_READLINE, 1, 141);
  request(d, OP_INPUT, 3, 143); request(d, OP_READLINE, 4, 144);
  CHECK(d.inputCount == 4);
  // Duplicate PID rejection is unchanged, even while the FIFO is full.
  request(d, OP_READLINE_PROMPT, 0, 144, 1, std::vector<uint32_t>(32, '!'));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE_PROMPT,0,144), uint32_t(STATUS_EBUSY)}));
  CHECK(d.receive(header(OP_READLINE_PROMPT, 2, 142))); CHECK(d.receive(3));
  CHECK(d.receive('/')); CHECK(d.receive('$')); CHECK(d.receive(' '));
  for (unsigned i = 3; i < 31; ++i) CHECK(d.receive(0));
  SPI.incoming = frame(5, 0);
  clockMicros += 1000; service(d);
  CHECK(d.lastReceived && !d.op && d.inputCount == 4);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE_PROMPT,2,142), uint32_t(STATUS_EBUSY)}));
  for (unsigned i = 0; i < 3; ++i) {
    unsigned polls = SPI.polls;
    clockMicros += 1000; service(d);
    CHECK(SPI.polls == polls + 1 && d.lastReceived && d.inputCount == 4);
    CHECK(Serial.output.empty() && Serial.writes == 0);
    CHECK(drain(d).empty()); // A retransmitted final word never repeats EBUSY.
  }
  // Busy response slots cause only reply backpressure, never human-input waits.
  for (unsigned i = 0; i < 4; ++i) request(d, OP_CONSOLE_INFO, 2, i);
  CHECK(d.receive(header(OP_READLINE_PROMPT, 2, 143))); CHECK(d.receive(1));
  for (unsigned i = 0; i < 31; ++i) CHECK(d.receive('!'));
  CHECK(!d.receive(0)); CHECK(!d.receive(0));
  CHECK(d.inputCount == 4 && Serial.output.empty());
  CHECK(drain(d).size() == 12); CHECK(d.receive(0));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE_PROMPT,2,143), uint32_t(STATUS_EBUSY)}));
  CHECK(!d.op && d.inputCount == 4);
  // With no human input yet, unrelated output and disk traffic still advance.
  Serial.space = 63;
  request(d, OP_OUTPUT, 2, 145, 77);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_OUTPUT,2,145), 0}));
  const std::string output = "OUTPUT pid=2 token=145 value=77\r\n";
  CHECK(Serial.output == output && Serial.writes == 0);
  Serial.space = 0;
  request(d, OP_FORMAT, 2, 146); finish(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_FORMAT,2,146), 0}));
  request(d, OP_READBLOCK, 2, 147, 0);
  auto block = drain(d);
  CHECK(block.size() == 66 && block[0] == response(OP_READBLOCK,2,147));
  for (unsigned i = 1; i < block.size(); ++i) CHECK(block[i] == 0);
  CHECK(d.inputCount == 4 && Serial.output == output && Serial.writes == 0);
  // Every earlier integer/text owner remains serviceable in FIFO order.
  const std::vector<std::string> lines{"-1\r\n", "plain\n", "7\n", "last\r\n"};
  const std::vector<std::vector<uint32_t>> replies{
    {response(OP_INPUT,0,140), 0, uint32_t(-1)}, lineResponse(1,141,"plain"),
    {response(OP_INPUT,3,143), 0, 7}, lineResponse(4,144,"last")};
  for (unsigned i = 0; i < lines.size(); ++i) {
    Serial.feed(lines[i]);
    unsigned polls = SPI.polls;
    clockMicros += 1000; service(d);
    CHECK(SPI.polls == polls + 1 && d.lastReceived);
    CHECK(d.inputCount == 3 - i && Serial.input.empty());
    CHECK(drain(d) == replies[i]);
    CHECK(Serial.output == output && Serial.writes == 0 && !d.op);
  }
  // Application retry sends the complete request again with a fresh token.
  auto prompt = std::vector<uint32_t>(32, 0);
  prompt[0] = '/'; prompt[1] = '$'; prompt[2] = ' ';
  Serial.space = 3;
  request(d, OP_READLINE_PROMPT, 2, 148, 3, prompt);
  CHECK(!d.op && d.inputCount == 1);
  CHECK(d.inputs[d.inputHead].pid == 2 && Serial.output == output + "/$ " && Serial.writes == 1);
  Serial.feed("ls\n"); d.terminal();
  CHECK(drain(d) == lineResponse(2,148,"ls",OP_READLINE_PROMPT));
  CHECK(!d.inputCount && Serial.output == output + "/$ " && Serial.writes == 1);
  // Another pending op9 also produces prompt-free EBUSY, not an SPI stall.
  Serial.space = 1;
  request(d, OP_READLINE_PROMPT, 0, 149, 1, std::vector<uint32_t>(32, '>'));
  request(d, OP_READLINE, 0, 150);
  request(d, OP_READLINE_PROMPT, 1, 151, 1, std::vector<uint32_t>(32, '?'));
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_READLINE,0,150), uint32_t(STATUS_EBUSY),
    response(OP_READLINE_PROMPT,1,151), uint32_t(STATUS_EBUSY)}));
  CHECK(!d.op && d.inputCount == 1 && Serial.output == output + "/$ >");
  Serial.feed("owned\n"); d.terminal();
  CHECK(drain(d) == lineResponse(0,149,"owned",OP_READLINE_PROMPT));
  Serial.space = 1;
  request(d, OP_READLINE_PROMPT, 1, 152, 1, std::vector<uint32_t>(32, '?'));
  CHECK(Serial.output == output + "/$ >?");
  Serial.feed("next\n"); d.terminal();
  CHECK(drain(d) == lineResponse(1,152,"next",OP_READLINE_PROMPT));
  CHECK(!d.inputCount && Serial.writes == 3);
}

void promptInvalidLines() {
  Device d;
  std::vector<std::string> lines{std::string(64, 'x'), std::string(500, 'y')};
  for (unsigned c = 0; c < 256; ++c)
    if (c != '\t' && c != '\r' && c != '\n' && (c < 32 || c > 126))
      lines.push_back(std::string("before") + char(c) + "after");
  for (const auto& line : lines) {
    Serial.space = 1;
    request(d, OP_READLINE_PROMPT, 2, 150, 1, std::vector<uint32_t>(32, '>'));
    request(d, OP_READLINE, 3, 151);
    Serial.feed(line + "\r\nnext\n");
    for (unsigned i = 0; i < 40; ++i) d.terminal();
    std::vector<uint32_t> expected{response(OP_READLINE_PROMPT,2,150), uint32_t(STATUS_EINVAL)};
    auto next = lineResponse(3,151,"next");
    expected.insert(expected.end(), next.begin(), next.end());
    CHECK(drain(d) == expected && !d.inputCount && Serial.input.empty());
  }
  CHECK(Serial.output == std::string(lines.size(), '>'));
  CHECK(EEPROM.writes.empty());
}

std::array<uint8_t, 448> payload(const Image& image) {
  EEPROM.bytes = image; EEPROM.pending = -1;
  Disk d; d.mount(); CHECK(d.active >= 0);
  std::array<uint8_t, 448> out;
  std::copy_n(image.begin() + d.active * 512 + 8, 448, out.begin());
  return out;
}
void cuts(bool format) {
  Disk original; formatDisk(original); writeDisk(original, 2, 0x11); writeDisk(original, 5, 0x22);
  Image before = EEPROM.bytes;
  auto oldData = payload(before);
  original.mount(); EEPROM.writes.clear();
  if (format) original.start(true, 0, nullptr);
  else { uint8_t b[64]; memset(b, 0x33, 64); original.start(false, 2, b); }
  finishDisk(original);
  Image after = EEPROM.bytes;
  auto newData = payload(after);
  auto writes = EEPROM.writes;
  CHECK(writes.size() > 60);
  CHECK(writes.front().address == 512 && writes.front().after == 0);
  CHECK(writes.back().address == 512 && writes.back().after == 0xA5);
  Image prefix = before;
  unsigned count = 0;
  for (const Write& w : writes) {
    CHECK(std::equal(prefix.begin(), prefix.begin() + 512, before.begin()));
    // Every completed-byte boundary, plus every possible torn marker byte.
    std::vector<unsigned> torn{w.before, w.after, 0, 255, unsigned(w.after ^ 0x5A)};
    if (w.address == 512) { torn.clear(); for (unsigned i = 0; i < 256; ++i) torn.push_back(i); }
    for (unsigned v : torn) {
      Image cut = prefix; cut[w.address] = uint8_t(v);
      auto recovered = payload(cut);
      CHECK(recovered == oldData || recovered == newData);
      ++count;
    }
    prefix[w.address] = w.after;
  }
  CHECK(prefix == after); CHECK(payload(after) == newData);
  std::cout << "power-cut images=" << count << " writes=" << writes.size() << '\n';
}

void initialCuts() {
  Disk disk; formatDisk(disk);
  auto writes = EEPROM.writes;
  Image prefix; prefix.fill(255);
  for (const Write& w : writes) {
    for (unsigned v : {unsigned(w.before), unsigned(w.after), 0u, 255u}) {
      EEPROM.bytes = prefix; EEPROM.bytes[w.address] = uint8_t(v);
      EEPROM.pending = -1;
      Disk boot; boot.mount();
      if (boot.active >= 0) {
        CHECK(boot.active == 0);
        for (unsigned i = 8; i < 456; ++i) CHECK(EEPROM.bytes[i] == 0);
      }
    }
    prefix[w.address] = w.after;
  }
  EEPROM.bytes = prefix;
  Disk boot; boot.mount(); CHECK(boot.active == 0 && boot.sequence == 1);
}

void allBlocks() {
  Device d; request(d, OP_FORMAT); finish(d); drain(d);
  for (unsigned block = 0; block < 7; ++block) {
    request(d, OP_WRITEBLOCK, 4, block, block, std::vector<uint32_t>(64, block + 1));
    finish(d); CHECK(drain(d).size() == 2);
  }
  for (unsigned block = 0; block < 7; ++block) {
    request(d, OP_READBLOCK, 4, block, block);
    auto r = drain(d); CHECK(r.size() == 66);
    for (unsigned i = 2; i < 66; ++i) CHECK(r[i] == block + 1);
  }
  // A queued READ owns its own snapshot, even if a later WRITE completes first.
  request(d, OP_READBLOCK, 1, 8, 0);
  request(d, OP_WRITEBLOCK, 1, 9, 0, std::vector<uint32_t>(64, 255));
  finish(d);
  auto r = drain(d); CHECK(r.size() == 68);
  for (unsigned i = 2; i < 66; ++i) CHECK(r[i] == 1);
  CHECK(r[66] == response(4,1,9) && r[67] == 0);
  for (unsigned bank = 0; bank < 2; ++bank) {
    unsigned base = bank * 512;
    CHECK(EEPROM.bytes[base] == 0xA5 && EEPROM.bytes[base+1] == 'C');
    CHECK(EEPROM.bytes[base+2] == 'B' && EEPROM.bytes[base+3] == 1);
    for (unsigned i = 456; i < 512; ++i) CHECK(EEPROM.bytes[base+i] == 255);
  }
}

void resequence(uint8_t bank, uint16_t seq) {
  unsigned base = bank * 512;
  EEPROM.bytes[base+4] = uint8_t(seq); EEPROM.bytes[base+5] = uint8_t(seq >> 8);
  uint16_t crc = 0xFFFF;
  for (unsigned i = 1; i < 456; ++i)
    if (i != 6 && i != 7) crc = crc16Byte(crc, EEPROM.bytes[base+i]);
  EEPROM.bytes[base+6] = uint8_t(crc); EEPROM.bytes[base+7] = uint8_t(crc >> 8);
}
void corruption() {
  Device d; d.begin(); CHECK(d.disk.active == -1); CHECK(EEPROM.writes.empty());
  request(d, OP_READBLOCK, 0, 1, 0);
  request(d, OP_WRITEBLOCK, 0, 2, 0, std::vector<uint32_t>(64, 0));
  CHECK((drain(d) == std::vector<uint32_t>{response(3,0,1), uint32_t(-5), response(4,0,2), uint32_t(-5)}));
  CHECK(EEPROM.writes.empty());
  formatDisk(d.disk); writeDisk(d.disk, 0, 7);
  CHECK(d.disk.active == 1);
  Image good = EEPROM.bytes;
  // Each stored byte is covered by marker/magic/version/sequence/CRC checks.
  for (unsigned i = 0; i < 456; ++i) {
    EEPROM.bytes = good; EEPROM.bytes[512+i] ^= 1;
    Disk x; x.mount(); CHECK(x.active == 0);
  }
  EEPROM.bytes = good; EEPROM.bytes[0] = 0; EEPROM.bytes[512+8] ^= 1;
  Disk invalid; invalid.mount(); CHECK(invalid.active == -1);
  CHECK(EEPROM.writes.size() > 0);
  formatDisk(invalid); Disk recovered; recovered.mount(); CHECK(recovered.active == 0);
  EEPROM.bytes = good; resequence(0, 65535); resequence(1, 0);
  Disk wrap; wrap.mount(); CHECK(wrap.active == 1 && wrap.sequence == 0);
  writeDisk(wrap, 1, 8); CHECK(wrap.active == 0 && wrap.sequence == 1);
  for (uint16_t seq : {uint16_t(1), uint16_t(0x8001)}) {
    EEPROM.bytes = good; resequence(0, 1); resequence(1, seq);
    Disk ambiguous; ambiguous.mount(); CHECK(ambiguous.active == -1);
    formatDisk(ambiguous);
    Disk reboot; reboot.mount(); CHECK(reboot.active == 0);
  }
  EEPROM.bytes = good;
  std::copy_n(EEPROM.bytes.begin(), 456, EEPROM.bytes.begin() + 512);
  Disk identical; identical.mount(); CHECK(identical.active == 0);
}

void failuresAndPolling() {
  Device d; d.begin(); formatDisk(d.disk); writeDisk(d.disk, 0, 1);
  int8_t previous = d.disk.active;
  EEPROM.fault = (1 - previous) * 512;
  request(d, OP_WRITEBLOCK, 0, 1, 0, std::vector<uint32_t>(64, 2));
  for (unsigned i = 0; i < 2000 && d.disk.busy(); ++i) service(d);
  CHECK(!d.disk.busy()); CHECK(d.disk.active == previous);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,1), uint32_t(-5)}));
  EEPROM.fault = (1 - previous) * 512 + 8;
  request(d, OP_WRITEBLOCK, 0, 2, 0, std::vector<uint32_t>(64, 3));
  for (unsigned i = 0; i < 2000 && d.disk.busy(); ++i) service(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(4,0,2), uint32_t(-5)}));
  CHECK(d.disk.active == previous);
  EEPROM.fault = -1;
  request(d, OP_WRITEBLOCK, 0, 3, 0, std::vector<uint32_t>(64, 4));
  SPI.incoming = frame(0);
  unsigned polls = SPI.polls;
  for (unsigned tick = 0; tick < 20; ++tick) {
    clockMicros += 1000; d.step();
  }
  CHECK(SPI.polls == polls + 20);
  CHECK(csEdges[csEdges.size()-2] == LOW && csEdges.back() == HIGH);
  // A pending EEPROM write cannot stall SPI; programming completion is external.
  while (EEPROM.pending < 0) { clockMicros += 1000; d.step(); }
  polls = SPI.polls;
  for (unsigned tick = 0; tick < 20; ++tick) { clockMicros += 1000; d.step(); }
  CHECK(SPI.polls == polls + 20);
  finish(d); drain(d);
  d.lastPoll = 0xFFFFFF00u; clockMicros = 0x00000300u;
  polls = SPI.polls; d.poll(); CHECK(SPI.polls == polls + 1);
  d.poll(); CHECK(SPI.polls == polls + 1);
}

void diagnostics() {
  Device d; d.begin();
  CHECK(Serial.output == "BOOT software_os_io 115200\r\n");
  CHECK(EEPROM.writes.empty());
  Serial.output.clear();
  clockMicros += 2000000;
  d.step();
  CHECK(SPI.polls == 1);
  CHECK(Serial.output == "WARN SPI_NO_VALID bad=1 rx=0,0\r\n");
  CHECK(!d.goodFrames && !d.badFrames);
  Serial.output.clear();
  clockMicros += 2000000;
  d.step();
  CHECK(Serial.output.empty());
  CHECK(!d.goodFrames && !d.badFrames);
  SPI.incoming = frame(0);
  clockMicros += 2000000;
  Serial.space = 47;
  d.step();
  CHECK(Serial.output.empty());
  CHECK(d.goodFrames == 1 && d.badFrames == 0);
  Serial.space = 48;
  d.status();
  CHECK(Serial.output == "INFO SPI_RECOVERED\r\n");
  CHECK(!d.goodFrames && !d.badFrames);
  CHECK(EEPROM.writes.empty());
  request(d, OP_INPUT, 2, 9);
  Serial.feed("42\n");
  d.step();
  CHECK((drain(d) == std::vector<uint32_t>{response(1,2,9), 0, 42}));
  d.goodFrames = 65535;
  Frame valid = frame(0);
  d.acceptFrame(valid.data());
  CHECK(d.goodFrames == 65535);
  d.badFrames = 65535;
  valid[7] ^= 1;
  d.acceptFrame(valid.data());
  CHECK(d.badFrames == 65535);
  Serial.output.clear();
  d.lastStatus = 0xFFFFFF00u;
  clockMicros = 0x00000300u;
  d.status();
  CHECK(Serial.output.empty());
  clockMicros += 2000000;
  d.status();
  CHECK(Serial.output == "WARN SPI_BAD bad=65535 rx=165,90\r\n");
  CHECK(Serial.output.size() <= 48);
}

void quietDiagnostics() {
  Device d; d.begin(); Serial.output.clear();
  SPI.incoming = frame(0);
  Serial.space = 0;
  for (unsigned i = 0; i < 5; ++i) {
    clockMicros += 2000000;
    d.step();
    CHECK(Serial.output.empty());
    CHECK(d.reportedLink == LINK_OK);
    CHECK(!d.goodFrames && !d.badFrames);
  }
  CHECK(SPI.polls == 5);
  CHECK(EEPROM.writes.empty());
  Serial.space = 63;
  request(d, OP_INPUT, 2, 9);
  Serial.feed("42\n");
  d.step();
  CHECK(Serial.output == "INPUT pid=2 token=9\r\n");
  CHECK((drain(d) == std::vector<uint32_t>{response(1,2,9), 0, 42}));
  request(d, OP_OUTPUT, 2, 10, 700);
  CHECK(Serial.output == "INPUT pid=2 token=9\r\nOUTPUT pid=2 token=10 value=700\r\n");
}

void diagnosticTransitions() {
  Device d;
  Frame good = frame(0), bad = good;
  bad[7] ^= 1;
  d.acceptFrame(good.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output.empty());
  d.acceptFrame(bad.data()); d.acceptFrame(good.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output == "WARN SPI_BAD bad=1 rx=165,90\r\n");
  Serial.output.clear();
  d.acceptFrame(bad.data()); d.acceptFrame(bad.data()); d.acceptFrame(good.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output.empty());
  d.acceptFrame(bad.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output == "WARN SPI_NO_VALID bad=1 rx=165,90\r\n");
  Serial.output.clear();
  clockMicros += 2000000; d.status();
  CHECK(Serial.output.empty() && d.reportedLink == LINK_NO_VALID);
  d.acceptFrame(good.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output == "INFO SPI_RECOVERED\r\n");
  Serial.output.clear();
  d.acceptFrame(good.data());
  clockMicros += 2000000; d.status();
  CHECK(Serial.output.empty());
  d.acceptFrame(bad.data());
  clockMicros += 2000000; Serial.space = 0; d.status();
  CHECK(Serial.output.empty() && d.badFrames == 1);
  CHECK(d.reportedLink == LINK_OK);
  Serial.space = 48; d.status();
  CHECK(Serial.output == "WARN SPI_NO_VALID bad=1 rx=165,90\r\n");
}

int main(int argc, char** argv) {
  try {
    resetHardware(); CHECK(argc == 2); std::string name = argv[1];
    if (name == "vectors") vectors();
    else if (name == "duplex") duplex();
    else if (name == "dispatcher") dispatcher();
    else if (name == "parser") parser();
    else if (name == "serial") serialLines();
    else if (name == "read_lines") readLines();
    else if (name == "invalid_read_lines") invalidReadLines();
    else if (name == "mixed_inputs") mixedInputQueue();
    else if (name == "read_line_backpressure") readLineBackpressure();
    else if (name == "write_text") writeText();
    else if (name == "invalid_write_text") invalidWriteText();
    else if (name == "write_text_retries") writeTextRetries();
    else if (name == "text_disk_snapshots") textDiskSnapshots();
    else if (name == "console_info") consoleInfo();
    else if (name == "prompt_immediate_input") promptImmediateInput();
    else if (name == "prompt_validation") promptValidation();
    else if (name == "prompt_backpressure") promptBackpressure();
    else if (name == "prompt_input_fifo") promptInputFifo();
    else if (name == "prompt_invalid_lines") promptInvalidLines();
    else if (name == "write_cuts") cuts(false);
    else if (name == "format_cuts") cuts(true);
    else if (name == "initial_cuts") initialCuts();
    else if (name == "all_blocks") allBlocks();
    else if (name == "corruption") corruption();
    else if (name == "failures_polling") failuresAndPolling();
    else if (name == "diagnostics") diagnostics();
    else if (name == "quiet_diagnostics") quietDiagnostics();
    else if (name == "diagnostic_transitions") diagnosticTransitions();
    else throw std::runtime_error("unknown case");
    std::cout << name << " OK\n";
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n'; return 1;
  }
}
"""


class TestIoProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="cminus-uno-tests-")
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        (folder / "avr").mkdir()
        for name, content in {
            "Arduino.h": ARDUINO_H,
            "EEPROM.h": EEPROM_H,
            "SPI.h": SPI_H,
            "avr/eeprom.h": "#pragma once\n#include <EEPROM.h>\ninline bool eeprom_is_ready() { return EEPROM.pending < 0; }\n",
            "harness.cpp": HARNESS,
        }.items():
            (folder / name).write_text(content, encoding="ascii")
        shutil.copyfile(SKETCH, folder / "sketch.ino")
        compiler = shutil.which("g++")
        if compiler:
            binary = folder / ("harness.exe" if os.name == "nt" else "harness")
            command = [compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                       "-I", str(folder), str(folder / "harness.cpp"), "-o", str(binary)]
            cls.runner = [str(binary)]
        elif os.name == "nt" and shutil.which("wsl"):
            prefix = ["wsl", "-d", "Ubuntu", "--"]
            linux = subprocess.run(prefix + ["wslpath", "-a", folder.as_posix()],
                                   check=True, capture_output=True, text=True).stdout.strip()
            command = prefix + ["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                                "-I", linux, linux + "/harness.cpp", "-o", linux + "/harness"]
            cls.runner = prefix + [linux + "/harness"]
        else:
            raise unittest.SkipTest("g++ or WSL Ubuntu g++ is required to execute the sketch")
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, name):
        result = subprocess.run(self.runner + [name], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_crc_flags_and_initial_state(self):
        self.run_case("vectors")

    def test_duplex_retries_ack_loss_and_backpressure(self):
        self.run_case("duplex")

    def test_four_inputs_do_not_block_dispatch_and_replies_are_fifo(self):
        self.run_case("dispatcher")

    def test_blocks_parser_validation_and_retry_last_word(self):
        self.run_case("parser")

    def test_terminal_signed_integer_lines_and_backpressure(self):
        self.run_case("serial")

    def test_readline_ascii_empty_maximum_and_crlf_boundaries(self):
        self.run_case("read_lines")

    def test_readline_overflow_nul_controls_and_discard_to_line_end(self):
        self.run_case("invalid_read_lines")

    def test_integer_and_text_input_share_fifo_and_pid_ownership(self):
        self.run_case("mixed_inputs")

    def test_readline_reply_backpressure_and_bounded_ingestion_keep_polling(self):
        self.run_case("read_line_backpressure")

    def test_writetext_exact_binary_bytes_and_all_lengths(self):
        self.run_case("write_text")

    def test_writetext_invalid_length_and_byte_drain_exactly_32_words(self):
        self.run_case("invalid_write_text")

    def test_writetext_uart_reply_backpressure_retries_and_polling(self):
        self.run_case("write_text_retries")

    def test_text_staging_preserves_disk_and_queued_reply_snapshots(self):
        self.run_case("text_disk_snapshots")

    def test_console_info_version_fifo_backpressure_and_no_eeprom_effects(self):
        self.run_case("console_info")

    def test_readline_prompt_arms_input_before_immediate_command(self):
        self.run_case("prompt_immediate_input")

    def test_readline_prompt_invalid_payload_drains_exactly_32_words(self):
        self.run_case("prompt_validation")

    def test_readline_prompt_backpressure_retries_without_early_input_or_output(self):
        self.run_case("prompt_backpressure")

    def test_readline_prompt_shares_fifo_and_pid_ownership_with_other_inputs(self):
        self.run_case("prompt_input_fifo")

    def test_readline_prompt_rejects_entire_invalid_or_overflowed_line(self):
        self.run_case("prompt_invalid_lines")

    def test_write_power_cut_at_every_programmed_byte(self):
        self.run_case("write_cuts")

    def test_format_power_cut_at_every_programmed_byte(self):
        self.run_case("format_cuts")

    def test_first_format_interruption_requires_explicit_retry(self):
        self.run_case("initial_cuts")

    def test_all_seven_blocks_and_queued_read_snapshot(self):
        self.run_case("all_blocks")

    def test_corruption_generation_wrap_and_explicit_recovery(self):
        self.run_case("corruption")

    def test_eeprom_failures_do_not_block_spi_polling(self):
        self.run_case("failures_polling")

    def test_boot_error_diagnostics_without_fpga_and_with_backpressure(self):
        self.run_case("diagnostics")

    def test_healthy_link_is_quiet_and_input_output_remain_unchanged(self):
        self.run_case("quiet_diagnostics")

    def test_only_error_state_changes_and_recovery_are_logged(self):
        self.run_case("diagnostic_transitions")


if __name__ == "__main__":
    unittest.main()
