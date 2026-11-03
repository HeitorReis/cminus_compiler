"""Compare C-minus shell outputs and raw disk between ISA model and original RTL.

Python generates raw terminal inputs/expected bytes, never implements commands.
The Verilog peripheral likewise provides only text and blocks.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from operating_system.target.model import BenchPeripheral, CPU
from operating_system.target.verify import advance, values
from tools.run_software_os_rtl import HOME, MODELSIM, MODULES

LINES = ['ls', 'nano a', 'hello', '.w', 'cat a', 'cp a b', 'mv b c',
         'ls', 'rm a', 'ps', 'mem 0 3', 'cd nope', 'pwd', 'exit']


def reference(manifest):
    peripheral = BenchPeripheral([bytes(64) for _ in range(7)])
    cpu = CPU(manifest, peripheral)
    # Let peers terminate while shell waits, just as the RTL stimulus does.
    advance(cpu, lambda: 2 in peripheral.waiting and
            values(cpu, manifest, 'state', 3) == [4, 4, 3], budget=1000000)
    for line in LINES:
        peripheral.feed_line(2, line)
        advance(cpu, lambda: 2 in peripheral.waiting or
                values(cpu, manifest, 'state', 3) == [4, 4, 4], budget=1500000)
    assert values(cpu, manifest, 'state', 3) == [4, 4, 4]
    return bytes(peripheral.text), b''.join(peripheral.blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image-dir', type=Path, default=ROOT / 'operating_system/target/build-shell')
    args = parser.parse_args()
    images = args.image_dir.resolve()
    manifest = json.loads((images / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('console') != 'shell' or manifest['rom_depth'] != 8192:
        raise ValueError('requires --console shell image with ROM8192')
    expected_text, expected_disk = reference(manifest)
    output = HOME / 'software_os_shell_build'
    output.mkdir(exist_ok=True)
    for name in ('rom.hex', 'ram.hex'):
        (output / name).write_bytes((images / name).read_bytes())
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    terminal = [byte for line in LINES for byte in
                line.encode('ascii').ljust(64, b'\0')]
    for name, data in [('lines', terminal), ('text', expected_text), ('disk', expected_disk)]:
        (output / (name + '.hex')).write_text(
            ''.join(f'{byte:02x}\n' for byte in data), encoding='ascii')
    config = [f'`define SHELL_STATE {manifest["data_labels"]["var_state"]}',
              f'`define SHELL_TEXT_SIZE {len(expected_text)}',
              f'`define SHELL_LINES {len(LINES)}']
    for name in ('rom', 'ram', 'lines', 'text', 'disk'):
        macro = 'LINES_FILE' if name == 'lines' else name.upper()
        config.append(f'`define SHELL_{macro} "{(output / (name + ".hex")).as_posix()}"')
    (output / 'software_shell_config.vh').write_text('\n'.join(config) + '\n', encoding='ascii')

    def run(command, label, timeout=240):
        result = subprocess.run([str(x) for x in command], cwd=output,
                                capture_output=True, text=True, timeout=timeout)
        text = result.stdout + result.stderr
        (output / (label + '.log')).write_text(text, encoding='utf-8')
        print(text[-2500:])
        if result.returncode or any(message in text for message in
                                   ('** Error:', '** Fatal:', 'Failed to open readmem file')):
            raise RuntimeError(f'{label} failed: {output}')
        return text

    if not (output / 'work').exists():
        run([MODELSIM / 'vlib.exe', output / 'work'], 'vlib')
    sources = [HOME / 'modules' / (name + '.v') for name in MODULES]
    sources += [HOME / 'mux_write_in_reg.v', HOME / 'integrated.v',
                HOME / 'tests/software_os_shell_tb.v']
    run([MODELSIM / 'vlog.exe', '-work', output / 'work', '+incdir+' + str(output), *sources], 'compile')
    text = run([MODELSIM / 'vsim.exe', '-c', '-lib', output / 'work',
                'software_os_shell_tb', '-do', 'onerror {quit -code 1}; run -all; quit -code 0'], 'shell')
    if 'PASS C_MINUS_SHELL' not in text:
        raise RuntimeError('RTL did not report shell acceptance')
    print(f'PASS: model/RTL agree on {len(expected_text)} console bytes and448 disk bytes')


if __name__ == '__main__':
    main()
