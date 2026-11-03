"""Compile ten canonical and ten standalone automatic C-minus programs for UNO flash."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile

from operating_system.target.build import ROOT, build_frontend, compile_source
from assembler import FullCode
from codegen import generate_assembly

TEXT_ORIGIN = 8192
CODE_WORDS = 512
DATA_BASE = 64
DATA_WORDS = 64
MAGIC = 0x434D5032
NAMES = ('soma', 'fat', 'fib', 'primo', 'maior', 'busca', 'bubble', 'mdc', 'matriz', 'carga',
         'asoma', 'afat', 'afib', 'aprimo', 'amaior', 'abusca', 'abubble', 'amdc',
         'amatriz', 'acarga')
SOURCES = (
    '01_soma_1_ate_n', '02_fatorial', '03_fibonacci', '04_numero_primo',
    '05_maior_elemento_vetor', '06_busca_linear_vetor', '07_bubble_sort',
    '08_mdc', '09_matriz_loops_aninhados', '10_carga_preempcao',
)
# These are editable standalone sources. Preset inputs execute as C-minus
# assignments on the FPGA; neither the builder nor the Arduino supplies input.
AUTO_SOURCES = tuple(Path(__file__).resolve().parent / 'programs_auto' / (name + '.cm')
                     for name in NAMES[len(SOURCES):])
TOKEN = re.compile(r'/\*.*?\*/|//[^\n]*|[A-Za-z_][A-Za-z_0-9]*', re.DOTALL)
WRAPPERS = """int input(void) { return hw_trap(1, 0); }
void output(int value) { hw_trap(2, value); return; }
int fork(void) { return hw_trap(4, 0); }
void yield(void) { hw_trap(5, 0); return; }
"""


def compose_user_source(source):
    """Rename identifier tokens only; the task entry receives its SP from the kernel."""
    tokens = [m.group() for m in TOKEN.finditer(source) if not m.group().startswith('/')]
    if 'user_main' in tokens:
        raise ValueError('source already uses reserved identifier user_main')
    if 'main' not in tokens:
        raise ValueError('source requires main')
    renamed = TOKEN.sub(lambda m: 'user_main' if m.group() == 'main' else m.group(), source)
    stubs = ''
    if 'hw_entry' in tokens:
        stubs = 'void task1(void) { return; }\nvoid task2(void) { return; }\n'
    return (WRAPPERS + renamed + '\nvoid task0(void) { user_main(); '
            'hw_trap(3, 0); while (1) { hw_trap(3, 0); } }\n' + stubs +
            'void main(void) { return; }\n')


def compile_program(source, index, *, frontend=None, distro='Ubuntu'):
    source = Path(source).resolve()
    try:
        source_label = source.relative_to(ROOT).as_posix()
    except ValueError:
        source_label = source.as_posix()
    original = source.read_bytes()
    combined = compose_user_source(original.decode('utf-8'))
    with tempfile.TemporaryDirectory(prefix='cminus-native-source-') as directory:
        staged = Path(directory) / 'user.cm'
        staged.write_text(combined, encoding='utf-8')
        ir = compile_source(staged, frontend=frontend, distro=distro)
    with contextlib.redirect_stdout(io.StringIO()):
        assembly = generate_assembly(ir, software_os=True, static_words=128)
    machine = FullCode(assembly.splitlines(), software_os=True,
                       data_limit=128, text_origin=TEXT_ORIGIN)
    if machine.response != '-> Success':
        raise ValueError(f'{source.name}: {machine.response}')
    code_count = len(machine.text_words)
    data_count = len(machine.data_image) - DATA_BASE
    entry = machine.text_labels['task0'] - TEXT_ORIGIN
    if not 0 < code_count <= CODE_WORDS:
        raise ValueError(f'{source.name}: code needs {code_count}/{CODE_WORDS} words')
    if not 0 <= data_count <= DATA_WORDS:
        raise ValueError(f'{source.name}: data needs {data_count}/{DATA_WORDS} words')
    if not 0 <= entry < code_count:
        raise ValueError(f'{source.name}: invalid task0 entry')
    data = machine.data_image[DATA_BASE:128]
    data += [0] * (DATA_WORDS - len(data))
    name = NAMES[index]
    header = [0] * 32
    header[:7] = [MAGIC, 1, code_count, entry, data_count,
                  sum(machine.text_words) & 0xFFFFFFFF, index]
    header[8:8 + len(name)] = name.encode('ascii')
    return {
        'name': name, 'program_index': index, 'source': source_label,
        'source_sha256': hashlib.sha256(original).hexdigest(),
        'build_source_sha256': hashlib.sha256(combined.encode('utf-8')).hexdigest(),
        'code_words': code_count, 'data_words': data_count, 'entry_offset': entry,
        'entry_pc': TEXT_ORIGIN + entry, 'text_origin': TEXT_ORIGIN,
        'words': machine.text_words, 'data': data, 'header': header,
        'text_labels': machine.text_labels,
    }


def validate_catalog(manifest):
    programs = manifest['programs']
    if len(programs) != len(NAMES):
        raise ValueError(f'catalog requires {len(NAMES)} programs')
    for index, program in enumerate(programs):
        words, data, header = program['words'], program['data'], program['header']
        if (program['name'] != NAMES[index] or program['program_index'] != index or
                not 0 < len(words) <= CODE_WORDS or len(data) != DATA_WORDS or len(header) != 32):
            raise ValueError(f'invalid catalog shape at {index}')
        if any(type(word) is not int or not 0 <= word <= 0xFFFFFFFF
               for word in [*words, *data, *header]):
            raise ValueError(f'catalog words must be unsigned native32 at {index}')
        if (header[:3] != [MAGIC, 1, len(words)] or not 0 <= header[3] < len(words) or
                not 0 <= header[4] <= DATA_WORDS or
                header[5:7] != [sum(words) & 0xFFFFFFFF, index] or
                header[7] != 0 or any(header[16:]) or
                header[8:16] != list(NAMES[index].encode('ascii')) + [0] * (8 - len(NAMES[index]))):
            raise ValueError(f'invalid native header at {index}')
        if (program['code_words'] != header[2] or program['entry_offset'] != header[3] or
                program['data_words'] != header[4] or program['text_origin'] != TEXT_ORIGIN or
                program['entry_pc'] != TEXT_ORIGIN + header[3] or any(data[header[4]:])):
            raise ValueError(f'inconsistent build counts at {index}')


def catalog_header(manifest):
    """All native words live in read-only AVR flash, with zero padding on reads."""
    validate_catalog(manifest)
    lines = ['// Generated by operating_system.preempt.programs; do not edit.',
             '#pragma once', '#include <stdint.h>', '#include <avr/pgmspace.h>',
             'namespace NativeCatalog {', f'const uint8_t COUNT = {len(NAMES)};']
    arrays, symbols = {}, []
    for index, program in enumerate(manifest['programs']):
        symbols.append({})
        for field in ('words', 'data', 'header'):
            words = program[field]
            key = (field, tuple(words))
            symbol = arrays.get(key)
            if symbol is not None:
                symbols[index][field] = symbol
                continue
            symbol = f'{field}_{index}'
            arrays[key] = symbols[index][field] = symbol
            lines.append(f'const uint32_t {symbol}[{len(words)}] PROGMEM = {{')
            for start in range(0, len(words), 8):
                lines.append('  ' + ', '.join(f'0x{word:08X}UL' for word in words[start:start + 8]) + ',')
            lines.append('};')
    lines += ['struct Program { const uint32_t *code, *data, *header; uint16_t size; };',
              'const Program programs[COUNT] PROGMEM = {']
    lines += [f'  {{{symbols[i]["words"]}, {symbols[i]["data"]}, '
              f'{symbols[i]["header"]}, {p["code_words"]}}},'
              for i, p in enumerate(manifest['programs'])]
    lines += ['};',
              'inline uint32_t read(uint8_t program, uint8_t kind, uint16_t offset) {',
              '  if (program >= COUNT) return 0;',
              '  const Program *p = &programs[program];',
              '  const uint32_t *base;',
              '  if (kind == 10) {',
              '    if (offset >= pgm_read_word(&p->size)) return 0;',
              '    base = reinterpret_cast<const uint32_t *>(pgm_read_ptr(&p->code));',
              '  } else if (kind == 11) {',
              '    if (offset >= 32) return 0;',
              '    base = reinterpret_cast<const uint32_t *>(pgm_read_ptr(&p->header));',
              '  } else if (kind == 12) {',
              '    if (offset >= 64) return 0;',
              '    base = reinterpret_cast<const uint32_t *>(pgm_read_ptr(&p->data));',
              '  } else return 0;',
              '  return pgm_read_dword(base + offset);', '}', '} // namespace NativeCatalog', '']
    return '\n'.join(lines)


def build_catalog(output_dir, *, frontend=None, distro='Ubuntu'):
    frontend = frontend or build_frontend(distro)
    sources = [ROOT / 'compiler/docs/input/cminus' / (stem + '.txt') for stem in SOURCES]
    sources.extend(AUTO_SOURCES)
    programs = [compile_program(source, i, frontend=frontend, distro=distro)
                for i, source in enumerate(sources)]
    manifest = {
        'schema_version': 1, 'profile': 'preempt-native', 'word_width': 32,
        'text_origin': TEXT_ORIGIN, 'code_limit': CODE_WORDS, 'data_limit': 128,
        'programs': programs, 'code_words_total': sum(p['code_words'] for p in programs),
        'catalog_words_total': sum(len(p['words']) + len(p['data']) + len(p['header']) for p in programs),
        'catalog_flash_words_total': sum(len(words) for field in ('words', 'data', 'header')
                                         for words in {tuple(p[field]) for p in programs}),
    }
    validate_catalog(manifest)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (output_dir / 'catalog.h').write_text(catalog_header(manifest), encoding='ascii')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path,
                        default=ROOT / 'operating_system/io_module/preempt_os_io')
    parser.add_argument('--wsl-distro', default='Ubuntu')
    args = parser.parse_args()
    manifest = build_catalog(args.output_dir, distro=args.wsl_distro)
    for program in manifest['programs']:
        print(f"{program['name']}: code {program['code_words']}/512, "
              f"data {program['data_words']}/64, entry +{program['entry_offset']}")
    print(f"Catalog: {manifest['catalog_flash_words_total'] * 4} flash bytes, "
          f"before AVR pointer table; {manifest['catalog_words_total'] * 4} native image bytes")


if __name__ == '__main__':
    main()
