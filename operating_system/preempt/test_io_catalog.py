"""Run the new UNO firmware, all legacy protocol cases, and native32 transfers."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from operating_system.target.tests import test_io_protocol as legacy

SKETCH_DIR = Path(__file__).resolve().parents[1] / 'io_module/preempt_os_io'
PGMSPACE_H = '''#pragma once
#define PROGMEM
template<class T> inline T pgm_read_ptr(const T *p) { return *p; }
inline uint16_t pgm_read_word(const uint16_t *p) { return *p; }
inline uint32_t pgm_read_dword(const uint32_t *p) { return *p; }
'''

NATIVE_CASES = r'''
void catalogProtocol() {
  Device d;
  Image before = EEPROM.bytes;
  Serial.space = 0;
  for (unsigned p = 0; p < NativeCatalog::COUNT; ++p) {
    request(d, OP_HEADER, 11, 255, p);
    auto words = drain(d);
    CHECK(words.size() == 34 && words[0] == response(OP_HEADER,11,255) && words[1] == 0);
    CHECK(std::equal(words.begin()+2, words.end(), expectedHeader[p]));
    uint32_t checksum = 0;
    for (unsigned offset = 0; offset < 512; offset += 32) {
      request(d, OP_CODE, 11, offset, p*512+offset);
      words = drain(d);
      CHECK(words.size() == 34 && words[0] == response(OP_CODE,11,offset) && words[1] == 0);
      for (unsigned i = 0; i < 32; ++i) {
        CHECK(words[i+2] == expectedCode[p][offset+i]);
        checksum += words[i+2];
      }
    }
    CHECK(checksum == expectedHeader[p][5]);
    for (unsigned offset = 0; offset < 64; offset += 32) {
      request(d, OP_DATA, 11, offset, p*64+offset);
      words = drain(d);
      CHECK(words.size() == 34 && words[0] == response(OP_DATA,11,offset) && words[1] == 0);
      CHECK(std::equal(words.begin()+2, words.end(), expectedData[p]+offset));
    }
  }
  CHECK(EEPROM.bytes == before && EEPROM.writes.empty());
  CHECK(Serial.output.empty() && !d.disk.busy() && !d.op);
}

void catalogErrors() {
  Device d;
  for (uint32_t arg : {uint32_t(NativeCatalog::COUNT), 255u, 0xFFFFFFFFu}) {
    request(d, OP_HEADER, 11, 250, arg);
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_HEADER,11,250), uint32_t(STATUS_EINVAL)}));
  }
  for (uint8_t op : {OP_CODE, OP_DATA}) {
    unsigned size = op == OP_CODE ? 512 : 64;
    for (uint32_t arg : {1u, 31u, 33u, size*NativeCatalog::COUNT, 0xFFFFFFFFu}) {
      request(d, op, 11, 251, arg);
      CHECK((drain(d) == std::vector<uint32_t>{response(op,11,251), uint32_t(STATUS_EINVAL)}));
      CHECK(!d.op);
    }
  }
  request(d, OP_HEADER, 11, 252, 0);
  CHECK(drain(d).size() == 34);
  CHECK(EEPROM.writes.empty());
}

void catalogSnapshots() {
  Device d;
  formatDisk(d.disk);
  Image before = EEPROM.bytes;
  auto writes = EEPROM.writes.size();
  request(d, OP_CODE, 10, 1, 0);
  request(d, OP_READBLOCK, 0, 2, 0);
  request(d, OP_HEADER, 11, 3, 9);
  request(d, OP_DATA, 1, 4, 0);
  CHECK(d.receive(header(OP_CODE, 2, 5)));
  CHECK(!d.receive(32)); CHECK(!d.receive(32));
  auto out = drain(d);
  CHECK(out.size() == 34+66+34+34);
  CHECK(std::equal(out.begin()+2, out.begin()+34, expectedCode[0]));
  CHECK(out[34] == response(OP_READBLOCK,0,2));
  for (unsigned i = 35; i < 100; ++i) CHECK(out[i] == 0);
  CHECK(out[100] == response(OP_HEADER,11,3));
  CHECK(std::equal(out.begin()+102, out.begin()+134, expectedHeader[9]));
  CHECK(std::equal(out.begin()+136, out.end(), expectedData[0]));
  CHECK(d.receive(32));
  out = drain(d);
  CHECK(out.size() == 34 && out[0] == response(OP_CODE,2,5));
  CHECK(std::equal(out.begin()+2, out.end(), expectedCode[0]+32));
  // Duplicate transport arguments do not dispatch twice.
  Frame h = frame(5, header(OP_HEADER,11,6));
  d.acceptFrame(h.data()); d.acceptFrame(h.data());
  Frame a = frame(1, 0);
  d.acceptFrame(a.data()); d.acceptFrame(a.data());
  out = drain(d);
  CHECK(out.size() == 34 && out[0] == response(OP_HEADER,11,6));
  CHECK(std::equal(out.begin()+2, out.end(), expectedHeader[0]));
  CHECK(EEPROM.bytes == before && EEPROM.writes.size() == writes);
}

void textEchoOrdering() {
  Device d;
  for (const std::string &prompt : {std::string("/$ "), std::string("editor> ")}) {
    Serial.space = 63;
    std::vector<uint32_t> bytes(32, 0);
    std::copy(prompt.begin(), prompt.end(), bytes.begin());
    request(d, OP_READLINE_PROMPT, 0, 7, prompt.size(), bytes);
    Serial.feed("ls\r\n");
    d.terminal(); d.terminal();
    CHECK(Serial.input.empty() && d.inputCount == 0);
    CHECK(Serial.output == prompt + "ls\r\n");
    CHECK(drain(d) == lineResponse(0, 7, "ls", OP_READLINE_PROMPT));
    std::vector<uint32_t> result(32, 0);
    result[0] = 'o'; result[1] = 'k'; result[2] = '\r'; result[3] = '\n';
    request(d, OP_WRITETEXT, 0, 8, 4, result);
    CHECK(Serial.output == prompt + "ls\r\nok\r\n");
    CHECK((drain(d) == std::vector<uint32_t>{response(OP_WRITETEXT,0,8),0}));
    Serial.output.clear();
  }
  for (const std::string &ending : {std::string("\r"), std::string("\n"), std::string("\r\n")}) {
    Serial.space = 63;
    request(d, OP_READLINE, 1, 9);
    Serial.feed("raw"+ending); d.terminal();
    CHECK(Serial.output == "raw\r\n");
    CHECK(drain(d) == lineResponse(1,9,"raw"));
    Serial.output.clear();
  }
}

void textEchoBackpressure() {
  Device d;
  request(d, OP_FORMAT, 11, 1);
  Serial.space = 3;
  std::vector<uint32_t> prompt(32,0); prompt[0]='/'; prompt[1]='$'; prompt[2]=' ';
  request(d, OP_READLINE_PROMPT, 0, 2, 3, prompt);
  Serial.feed("ls\r\n");
  d.terminal();
  CHECK(Serial.input.size() == 4 && Serial.output == "/$ " && d.readyCount == 0);
  auto polls = SPI.polls;
  auto offset = d.disk.offset;
  clockMicros += 1000; service(d);
  CHECK(SPI.polls == polls+1 && d.disk.offset > offset && d.disk.busy());
  CHECK(Serial.input.size() == 4 && d.readyCount == 0);
  Serial.space = 1; d.terminal();
  CHECK(Serial.output == "/$ l" && Serial.input.size() == 3 && d.readyCount == 0);
  Serial.space = 1; d.terminal();
  CHECK(Serial.output == "/$ ls" && Serial.input.size() == 2 && d.readyCount == 0);
  Serial.space = 1; d.terminal();
  CHECK(Serial.output == "/$ ls" && Serial.input.size() == 2 && d.readyCount == 0);
  Serial.space = 2; d.terminal();
  CHECK(Serial.output == "/$ ls\r\n" && Serial.input.empty() && d.readyCount == 1);
  d.terminal();
  CHECK(Serial.output == "/$ ls\r\n");
  CHECK(drain(d) == lineResponse(0,2,"ls",OP_READLINE_PROMPT));
  finish(d);
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_FORMAT,11,1),0}));
}

void numericEchoUnchanged() {
  Device d;
  Serial.space = 0;
  request(d, OP_INPUT, 1, 3);
  Serial.feed("-42\r\n"); d.terminal();
  CHECK(Serial.input.empty() && Serial.output.empty());
  CHECK((drain(d) == std::vector<uint32_t>{response(OP_INPUT,1,3),0,uint32_t(-42)}));
}
'''


class CatalogProtocolTests(legacy.TestIoProtocol):
    echo_enabled = False

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='cminus-native-uno-')
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        (folder / 'avr').mkdir()
        manifest = json.loads((SKETCH_DIR / 'manifest.json').read_text())
        expected = []
        for field, name, size in (('words', 'expectedCode', 512), ('header', 'expectedHeader', 32),
                                  ('data', 'expectedData', 64)):
            rows = []
            for program in manifest['programs']:
                words = program[field] + [0] * (size - len(program[field]))
                rows.append('{' + ','.join(f'{word}u' for word in words) + '}')
            expected.append(f'const uint32_t {name}[{len(manifest["programs"])}][{size}] = {{' + ',\n'.join(rows) + '};\n')
        harness = legacy.HARNESS.replace('op == OP_WRITETEXT || op == OP_READLINE_PROMPT)',
                    'op == OP_WRITETEXT || op == OP_READLINE_PROMPT || op == OP_CODE || op == OP_HEADER || op == OP_DATA)')
        harness = re.sub(r'(response\(OP_CONSOLE_INFO[^\n]*?), 0, 2', r'\1, 0, 3', harness)
        harness = harness.replace('BOOT software_os_io', 'BOOT preempt_os_io')
        harness = harness.replace('int main(int argc, char** argv)',
                                  '\n'.join(expected) + NATIVE_CASES + '\nint main(int argc, char** argv)')
        harness = harness.replace('if (name == "vectors")',
                                  'if (name == "catalog") catalogProtocol();\n'
                                  '    else if (name == "catalog_errors") catalogErrors();\n'
                                  '    else if (name == "catalog_snapshots") catalogSnapshots();\n'
                                  '    else if (name == "echo_order") textEchoOrdering();\n'
                                  '    else if (name == "echo_backpressure") textEchoBackpressure();\n'
                                  '    else if (name == "echo_numeric") numericEchoUnchanged();\n'
                                  '    else if (name == "vectors")')
        for name, content in {
            'Arduino.h': legacy.ARDUINO_H, 'EEPROM.h': legacy.EEPROM_H, 'SPI.h': legacy.SPI_H,
            'avr/eeprom.h': '#pragma once\n#include <EEPROM.h>\ninline bool eeprom_is_ready() { return EEPROM.pending < 0; }\n',
            'avr/pgmspace.h': PGMSPACE_H, 'harness.cpp': harness,
        }.items():
            (folder / name).write_text(content, encoding='ascii')
        sketch = (SKETCH_DIR / 'preempt_os_io.ino').read_text()
        if not cls.echo_enabled:
            sketch = sketch.replace('const bool ECHO_TEXT = true;', 'const bool ECHO_TEXT = false;')
        (folder / 'sketch.ino').write_text(sketch, encoding='ascii')
        shutil.copyfile(SKETCH_DIR / 'catalog.h', folder / 'catalog.h')
        compiler = shutil.which('g++')
        if compiler:
            binary = folder / ('harness.exe' if os.name == 'nt' else 'harness')
            command = [compiler, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
                       '-I', str(folder), str(folder / 'harness.cpp'), '-o', str(binary)]
            cls.runner = [str(binary)]
        elif os.name == 'nt' and shutil.which('wsl'):
            prefix = ['wsl', '-d', 'Ubuntu', '--']
            linux = subprocess.run(prefix + ['wslpath', '-a', folder.as_posix()], check=True,
                                   capture_output=True, text=True).stdout.strip()
            command = prefix + ['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
                                '-I', linux, linux + '/harness.cpp', '-o', linux + '/harness']
            cls.runner = prefix + [linux + '/harness']
        else:
            raise unittest.SkipTest('g++ or WSL Ubuntu g++ required')
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def test_all_native_program_words_headers_data_padding_and_no_eeprom_writes(self):
        self.run_case('catalog')

    def test_native_errors_have_no_payload_and_parser_recovers(self):
        self.run_case('catalog_errors')

    def test_native_reply_queue_snapshots_backpressure_and_transport_retries(self):
        self.run_case('catalog_snapshots')


class EchoProtocolTests(unittest.TestCase):
    echo_enabled = True
    setUpClass = classmethod(CatalogProtocolTests.setUpClass.__func__)
    run_case = legacy.TestIoProtocol.run_case

    def test_prompt_text_echo_crlf_once_and_result_line_ordering(self):
        self.run_case('echo_order')

    def test_echo_uart_backpressure_keeps_spi_and_disk_advancing(self):
        self.run_case('echo_backpressure')

    def test_numeric_input_remains_without_echo_or_uart_space_dependency(self):
        self.run_case('echo_numeric')


if __name__ == '__main__':
    unittest.main()
