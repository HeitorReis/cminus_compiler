"""Native catalog/compiler regressions; the CPU below only stubs syscall I/O."""

import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from operating_system.preempt.programs import (
    AUTO_SOURCES, NAMES, ROOT, SOURCES, TEXT_ORIGIN, build_catalog, catalog_header,
    compose_user_source, compile_program, validate_catalog,
)
from assembler import FullCode
from codegen import generate_assembly
from operating_system.target.build import build_frontend, compile_source
from operating_system.target.model import CPU
from operating_system.preempt.model import CatalogPeripheral, PreemptCPU
from tools.run_machine_code import SELECTED_TEN_PRESET_VECTORS, decode_instruction, to_signed32, evaluate_condition


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='cminus-catalog-test-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.frontend = build_frontend()
        cls.catalog = build_catalog(cls.temp.name, frontend=cls.frontend)

    def test_manifest_header_counts_hashes_and_generated_flash_match(self):
        loaded = json.loads((Path(self.temp.name) / 'manifest.json').read_text())
        self.assertEqual(loaded, self.catalog)
        self.assertEqual((Path(self.temp.name) / 'catalog.h').read_text(), catalog_header(loaded))
        self.assertEqual(NAMES, ('soma', 'fat', 'fib', 'primo', 'maior', 'busca', 'bubble',
                                 'mdc', 'matriz', 'carga', 'asoma', 'afat', 'afib', 'aprimo',
                                 'amaior', 'abusca', 'abubble', 'amdc', 'amatriz', 'acarga'))
        self.assertEqual(len(loaded['programs']), 20)
        self.assertIn('const uint8_t COUNT = 20;', catalog_header(loaded))
        sources = [ROOT / 'compiler/docs/input/cminus' / (stem + '.txt') for stem in SOURCES]
        sources.extend(AUTO_SOURCES)
        for index, program in enumerate(loaded['programs']):
            self.assertEqual(program['source'], sources[index].relative_to(ROOT).as_posix())
            self.assertEqual(program['source_sha256'], hashlib.sha256(sources[index].read_bytes()).hexdigest())
            self.assertLessEqual(program['code_words'], 512)
            self.assertLessEqual(program['data_words'], 64)
            self.assertEqual(program['entry_pc'], program['text_labels']['task0'])
            self.assertNotEqual(program['entry_pc'], program['text_labels']['main'])

    def test_catalog_rejects_corruption_count_overflow_and_byte_truncation(self):
        mutations = (
            lambda p: p['words'].__setitem__(0, p['words'][0] ^ 1),
            lambda p: p['header'].__setitem__(3, 512),
            lambda p: p['header'].__setitem__(4, 65),
            lambda p: p['header'].__setitem__(8, 0),
            lambda p: p['data'].__setitem__(63, 0xFFFFFFFF),
            lambda p: p['words'].__setitem__(0, -1),
            lambda p: p.__setitem__('words', p['words'] * 4),
        )
        for index in (0, 10, 19):
            for mutate in mutations:
                with self.subTest(index=index, mutation=mutate):
                    catalog = copy.deepcopy(self.catalog)
                    mutate(catalog['programs'][index])
                    with self.assertRaises(ValueError):
                        validate_catalog(catalog)
        for count in (0, 10, 19, 21):
            with self.subTest(count=count):
                catalog = copy.deepcopy(self.catalog)
                catalog['programs'] = (catalog['programs'] * 2)[:count]
                with self.assertRaises(ValueError):
                    validate_catalog(catalog)

    def test_flash_deduplicates_code_and_data_without_changing_logical_images(self):
        before = copy.deepcopy(self.catalog)
        header = catalog_header(self.catalog)
        self.assertEqual(self.catalog, before)
        # Four automatic programs need no preset assignment and compile exactly
        # like their canonical counterpart; keep a single flash copy of each.
        for original in (4, 6, 8, 9):
            automatic = original + 10
            self.assertEqual(self.catalog['programs'][original]['words'],
                             self.catalog['programs'][automatic]['words'])
            self.assertNotIn(f'const uint32_t words_{automatic}[', header)
            self.assertIn(f'  {{words_{original}, ', header)
        for field in ('words', 'data'):
            unique = {tuple(program[field]) for program in self.catalog['programs']}
            self.assertEqual(header.count(f'const uint32_t {field}_'), len(unique))
        saved = (self.catalog['catalog_words_total'] - self.catalog['catalog_flash_words_total']) * 4
        self.assertGreaterEqual(saved, 904)

    def test_main_rename_preserves_comments_and_other_identifiers(self):
        source = '/* main user_main */ void main(void) { int domain; domain = 1; return; }'
        composed = compose_user_source(source)
        self.assertIn('/* main user_main */ void user_main(void)', composed)
        self.assertIn('int domain; domain = 1;', composed)
        self.assertNotIn('task1', composed)
        self.assertIn('void task1', compose_user_source('void main(void) { hw_entry(1); return; }'))

    def test_all_twenty_execute_from_task0_with_kernel_sp_and_canonical_outputs(self):
        # Reuse the original instruction bench. No kernel, scheduler, or loader policy here.
        vectors = [(inputs, expected) for _, inputs, expected in SELECTED_TEN_PRESET_VECTORS]
        vectors += [((), expected) for _, _, expected in SELECTED_TEN_PRESET_VECTORS]
        self.assertEqual(len(self.catalog['programs']), len(vectors))
        for program, (inputs, expected) in zip(self.catalog['programs'], vectors):
            with self.subTest(name=program['name']):
                cpu = CPU({'words': [0] * TEXT_ORIGIN + program['words'],
                           'data': [0] * 64 + program['data']})
                cpu.pc = program['entry_pc']
                cpu.registers[29] = cpu.registers[31] = 159
                pending, output = iter(inputs), []
                lowest_sp = 159
                for _ in range(100000):
                    self.assertNotEqual(cpu.pc, program['text_labels']['main'])
                    instruction = decode_instruction(cpu.rom[cpu.pc])
                    if instruction.type_code == 2:
                        self.assertEqual(instruction.funct, 8)
                        op, arg = cpu.registers[1:3]
                        if op == 3:
                            break
                        if op == 1:
                            cpu.registers[0] = next(pending) & 0xFFFFFFFF
                        elif op == 2:
                            output.append(to_signed32(arg))
                            cpu.registers[0] = 0
                        else:
                            self.fail(f'unexpected syscall {op}')
                        cpu.pc += 1
                    else:
                        cpu.step()
                    lowest_sp = min(lowest_sp, cpu.registers[29])
                    self.assertGreaterEqual(lowest_sp, 159 - 32)
                    self.assertLessEqual(cpu.registers[29], 159)
                else:
                    self.fail('program did not exit')
                self.assertEqual(output, list(expected))
                self.assertIsNone(next(pending, None))
                print(f"{program['name']}: observed stack {159 - lowest_sp}/32 words")

    def test_auto_images_finish_without_input_across_timer_context_restores(self):
        # Exercise the real preemption/mapping mechanisms on one image at a time.
        # Resume the saved context directly: this bench has no scheduler policy.
        for program, (_, _, expected) in zip(self.catalog['programs'][10:], SELECTED_TEN_PRESET_VECTORS):
            with self.subTest(name=program['name']):
                peripheral = CatalogPeripheral(self.catalog)
                cpu = PreemptCPU({'words': [0] * TEXT_ORIGIN, 'data': [0] * 3072},
                                 peripheral, quantum=17)
                cpu.rom[TEXT_ORIGIN:TEXT_ORIGIN + program['code_words']] = program['words']
                cpu.memory[1536:1600] = program['data']
                cpu.pc = program['entry_pc']
                cpu.registers[29] = cpu.registers[31] = 159
                cpu.armed = (64, 99)
                cpu.user_mode = True
                output, preemptions = [], 0
                for _ in range(100000):
                    before = len(cpu.traps)
                    cpu.step()
                    if len(cpu.traps) == before:
                        self.assertTrue(cpu.user_mode)
                        self.assertGreaterEqual(cpu.registers[29], 128)
                        self.assertLessEqual(cpu.registers[29], 159)
                        continue
                    self.assertIn(cpu.cause, (0, 1), f'fault in {program["name"]}')
                    if cpu.cause == 0:
                        preemptions += 1
                    else:
                        op, arg = cpu.memory[65:67]
                        if op == 3:
                            break
                        self.assertEqual(op, 2, 'automatic programs must never request input')
                        output.append(to_signed32(arg))
                        cpu.memory[64] = 0  # output syscall return value, saved r0
                    cpu.restore(64)
                else:
                    self.fail('automatic image did not exit under preemption')
                self.assertEqual(output, list(expected))
                self.assertGreater(preemptions, 0)
                self.assertFalse(peripheral.inputs)
                self.assertFalse(peripheral.commands)

    def test_catalog_peripheral_reads_all_twenty_images_without_numeric_input(self):
        peripheral = CatalogPeripheral(self.catalog)
        for index, program in enumerate(self.catalog['programs']):
            for op, field, scale, offsets in ((10, 'words', 512, range(0, 512, 32)),
                                              (11, 'header', 1, (0,)),
                                              (12, 'data', 64, (0, 32))):
                for offset in offsets:
                    header = 0xC0000B00 | (op << 16)
                    peripheral.send(header)
                    peripheral.send(index * scale + offset)
                    expected = program[field][offset:offset + 32]
                    self.assertEqual([peripheral.receive() for _ in range(34)],
                                     [0xD0000000 | (header & 0xFFFFFF), 0,
                                      *expected, *([0] * (32 - len(expected)))])
        for op, scale in ((10, 512), (11, 1), (12, 64)):
            header = 0xC0000B00 | (op << 16)
            peripheral.send(header)
            peripheral.send(20 * scale)
            self.assertEqual([peripheral.receive() for _ in range(2)],
                             [0xD0000000 | (header & 0xFFFFFF), 0xFFFFFFEA])
            self.assertFalse(peripheral.outgoing)
        self.assertFalse(peripheral.inputs)

    def test_generated_flash_reader_preserves_full_images_and_zero_padding(self):
        folder = Path(self.temp.name)
        (folder / 'avr').mkdir(exist_ok=True)
        (folder / 'avr/pgmspace.h').write_text('''#pragma once
#define PROGMEM
template<class T> inline T pgm_read_ptr(const T *p) { return *p; }
inline uint16_t pgm_read_word(const uint16_t *p) { return *p; }
inline uint32_t pgm_read_dword(const uint32_t *p) { return *p; }
''', encoding='ascii')
        checks = ['#include <cassert>', '#include "catalog.h"', 'int main() {',
                  'assert(NativeCatalog::COUNT == 20);']
        for index, program in enumerate(self.catalog['programs']):
            for kind, field, limit in ((10, 'words', 512), (11, 'header', 32), (12, 'data', 64)):
                words = ','.join(f'{word}u' for word in program[field])
                checks += ['{ const uint32_t expected[] = {' + words + '};',
                           f'for (unsigned offset = 0; offset <= {limit}; ++offset)',
                           f'  assert(NativeCatalog::read({index}, {kind}, offset) ==',
                           '    (offset < sizeof(expected)/sizeof(expected[0]) ? expected[offset] : 0));',
                           '}']
        checks += ['assert(NativeCatalog::read(20, 11, 0) == 0);',
                   'assert(NativeCatalog::read(0, 99, 0) == 0);', '}']
        source = folder / 'flash_reader.cpp'
        source.write_text('\n'.join(checks), encoding='ascii')
        compiler = shutil.which('g++')
        if compiler:
            binary = folder / ('flash_reader.exe' if os.name == 'nt' else 'flash_reader')
            command = [compiler, '-I', str(folder), str(source), '-o', str(binary)]
            runner = [str(binary)]
        elif os.name == 'nt' and shutil.which('wsl'):
            prefix = ['wsl', '-d', 'Ubuntu', '--']
            linux = subprocess.run(prefix + ['wslpath', '-a', folder.as_posix()],
                                   check=True, capture_output=True, text=True).stdout.strip()
            command = prefix + ['g++', '-I', linux, linux + '/flash_reader.cpp',
                                '-o', linux + '/flash_reader']
            runner = prefix + [linux + '/flash_reader']
        else:
            self.skipTest('g++ or WSL Ubuntu g++ required to check the generated flash reader')
        compiled = subprocess.run(command, capture_output=True, text=True, timeout=60)
        self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
        executed = subprocess.run(runner, capture_output=True, text=True, timeout=60)
        self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)

    def test_intrinsics_frontend_and_lowering_and_kernel_memory_overrides(self):
        source = '''int saved[35]; int kernel[35];
void task0(void) { return; } void task1(void) { return; } void task2(void) { return; }
void main(void) { int result;
  hw_arm(saved, kernel); hw_map(2048); hw_install(511, 1234);
  result = hw_trap(4, 0); result = hw_cause();
  hw_write(4095, result); result = hw_read(4095); return; }
'''
        path = Path(self.temp.name) / 'intrinsics.cm'
        path.write_text(source)
        ir = compile_source(path, frontend=self.frontend)
        with contextlib.redirect_stdout(io.StringIO()):
            assembly = generate_assembly(ir, software_os=True, static_words=2048, initial_sp=4095)
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=2048)
        self.assertEqual(machine.response, '-> Success')
        for text in ('arm: r1, r2', 'map: r1', 'install: r1, r2',
                     'trap: r1, r2', 'cause: r0', 'store: [r1] = r2', 'load: r0 = [r1]',
                     'movi: r29 = 4095'):
            self.assertIn(text, assembly)

    def test_compile_explicit_fixture_outside_repository_keeps_source_metadata(self):
        source = Path(self.temp.name) / 'fixture.cm'
        source.write_text('void main(void) { output(7); return; }', encoding='ascii')
        program = compile_program(source, 9, frontend=self.frontend)
        self.assertEqual(program['source'], source.resolve().as_posix())
        self.assertEqual(program['header'][6], 9)
        self.assertLessEqual(program['code_words'], 512)


class AssemblerCatalogTests(unittest.TestCase):
    @staticmethod
    def step_compact(cpu):
        word = cpu.rom[cpu.pc]
        instruction = decode_instruction(word)
        if instruction.type_code == 2 and instruction.funct == 10:
            if evaluate_condition(instruction.cond, cpu.flags):
                cpu.registers[instruction.rd] = cpu.memory[word & 0x7FFF]
            cpu.pc += 1
            cpu.steps += 1
        else:
            cpu.step()

    def test_compact_literals_are_opt_in_single_words_with_deduplicated_ram_pool(self):
        source = ['movi: r4 = 123456', 'movi: r31 = 123456', 'moveqi: r6 = -123456',
                  'ret:', '.data', 's: .space 2047']
        compact = FullCode(source, software_os=True, data_limit=4096, compact_literals=True)
        default = FullCode(source, software_os=True, data_limit=4096)
        explicit = FullCode(source, software_os=True, data_limit=4096, compact_literals=False)
        self.assertEqual(compact.response, '-> Success')
        self.assertEqual(default.response, '-> Success')
        self.assertEqual(default.text_words, explicit.text_words)
        self.assertEqual(default.data_image, explicit.data_image)
        self.assertEqual(len(default.text_words) - len(compact.text_words), 9)
        self.assertEqual(compact.text_words[:3], [0x08A207FF, 0x08AF87FF, 0x18A30800])
        self.assertEqual(compact.data_image[2047:], [123456, (-123456) & 0xFFFFFFFF])
        cpu = CPU({'words': compact.text_words, 'data': compact.data_image})
        cpu.flags = [1, 0, 0, 0]
        for _ in range(3):
            self.step_compact(cpu)
        self.assertEqual(cpu.registers[4], 123456)
        self.assertEqual(cpu.registers[31], 123456)
        self.assertEqual(cpu.registers[6], (-123456) & 0xFFFFFFFF)
        self.assertEqual(cpu.flags, [1, 0, 0, 0])
        cpu.pc = 2
        cpu.flags = [0, 1, 0, 0]
        cpu.registers[6] = 77
        self.step_compact(cpu)
        self.assertEqual(cpu.registers[6], 77)
        self.assertEqual(cpu.flags, [0, 1, 0, 0])
        self.assertIn('lit eq r6 = [2048]', compact.decode_machine_code())
        for options in ({}, {'software_os': True}):
            self.assertIn('Error', FullCode(['lit: r4 = [64]'], **options).response)
        for address in (32768, -1):
            self.assertIn('Error', FullCode([f'lit: r4 = [{address}]'], software_os=True,
                                           compact_literals=True).response)

    def test_compact_multi_long_branch_relaxation_and_relocated_label_literals(self):
        source = ['start:', 'movi: r4 = farB', 'b: farA'] + ['movi: r7 = 0'] * 600
        source += ['near:', 'movi: r5 = 123456', 'b: farB'] + ['movi: r7 = 0'] * 600
        source += ['farA:', 'b: near'] + ['movi: r7 = 0'] * 600 + ['farB:', 'ret:',
                                                                              '.data', 's: .space 64']
        for origin in (0, 8192):
            with self.subTest(origin=origin):
                code = FullCode(source, software_os=True, data_limit=128,
                                compact_literals=True, text_origin=origin)
                self.assertEqual(code.response, '-> Success')
                self.assertEqual(len(code.text_words), 1809)
                self.assertEqual(code.text_labels['farB'], origin + 1808)
                self.assertEqual(code.data_image[64], origin + 1808)
                cpu = CPU({'words': [0] * origin + code.text_words, 'data': code.data_image})
                cpu.pc = origin
                for _ in range(8):
                    self.step_compact(cpu)
                self.assertEqual(cpu.pc, code.text_labels['farB'])
                self.assertEqual(cpu.registers[4], code.text_labels['farB'])
                self.assertEqual(cpu.registers[5], 123456)
                for plan in code._instruction_plans.values():
                    if plan['kind'] == 'long_branch':
                        self.assertEqual(plan['size'], 2)
                        self.assertIn(plan['target_address'], code.text_labels.values())

    def test_extensions_encode_exact_fields_and_are_profile_gated(self):
        lines = ['arm: r1, r2', 'map: r1', 'install: r1, r2', 'trap: r1, r2', 'cause: r0']
        machine = FullCode(lines, software_os=True)
        self.assertEqual(machine.response, '-> Success')
        self.assertEqual(machine.text_words, [0x08500440, 0x08600400, 0x08700440,
                                              0x08800440, 0x08900000])
        for line in lines:
            self.assertIn('Error', FullCode([line]).response)
            self.assertIn('Error', FullCode([line], microos=True).response)
            self.assertIn('Error', FullCode([line.replace(':', 'i:')], software_os=True).response)

    def test_relocation_changes_absolute_labels_without_text_padding(self):
        lines = ['start:', 'movi: r4 = target', 'bi: target', 'movi: r5 = 1',
                 'target:', 'ret:', '.data', 'stack: .space 64']
        code = FullCode(lines, software_os=True, data_limit=128, text_origin=8192)
        self.assertEqual(code.response, '-> Success')
        self.assertEqual(code.text_labels, {'start': 8192, 'target': 8198})
        self.assertEqual(len(code.text_words), 7)
        self.assertEqual(code.data_image[64], 8198)
        self.assertEqual(code.text_words[4] & 1023, 2)
        # Long branches at relocated origins materialize the absolute target.
        lines = ['bi: far'] + ['movi: r4 = 0'] * 620 + ['far:', 'ret:', '.data', 's: .space 64']
        code = FullCode(lines, software_os=True, data_limit=128, text_origin=8192)
        self.assertEqual(code.response, '-> Success')
        self.assertEqual(len(code.text_words), 626)
        self.assertEqual(code.data_image[64], code.text_labels['far'])

    def test_literal_addresses_through_last_word_of_full_4096_ram(self):
        for address in (511, 512, 1023, 1024, 2047, 2048, 4095):
            with self.subTest(address=address):
                code = FullCode(['movi: r4 = 123456', 'ret:', '.data', f's: .space {address}'],
                                software_os=True, data_limit=4096)
                self.assertEqual(code.response, '-> Success')
                self.assertEqual(len(code.text_words), 5)
                cpu = CPU({'words': code.text_words, 'data': code.data_image + [0] * (4096 - len(code.data_image))})
                cpu.run(4)
                self.assertEqual(cpu.registers[4], 123456)
        code = FullCode(['movi: r4 = 123456', '.data', 's: .space 128'],
                        software_os=True, data_limit=128)
        self.assertIn('Error', code.response)


if __name__ == '__main__':
    unittest.main()
