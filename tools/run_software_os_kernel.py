"""Run the compiled C-minus kernel on the extended original RTL datapath."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
HOME = ROOT / 'processor/Processor_home_testing'
MODELSIM = Path('D:/intelFPGA/20.1/modelsim_ase/win32aloem')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image-dir', type=Path, default=ROOT / 'operating_system/target/build')
    args = parser.parse_args()
    images = args.image_dir.resolve()
    manifest = json.loads((images / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['profile'] != 'software-os' or manifest['rom_depth'] != 4096:
        raise ValueError('bench expects the 4096-word software-os image')
    output = HOME / 'software_os_kernel_build'
    output.mkdir(exist_ok=True)
    for name in ('rom.hex', 'ram.hex'):
        (output / name).write_bytes((images / name).read_bytes())
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    configuration = '\n'.join([
        f'`define KERNEL_ROM "{(output / "rom.hex").as_posix()}"',
        f'`define KERNEL_RAM "{(output / "ram.hex").as_posix()}"',
        f'`define KERNEL_STATE {manifest["data_labels"]["var_state"]}', '',
    ])
    (output / 'software_kernel_config.vh').write_text(configuration, encoding='ascii')

    def run(arguments, name, timeout=180):
        result = subprocess.run([str(value) for value in arguments], cwd=output,
                                capture_output=True, text=True, timeout=timeout)
        text = result.stdout + result.stderr
        (output / (name + '.log')).write_text(text, encoding='utf-8')
        print(text[-5000:])
        if result.returncode or '** Error:' in text or '** Fatal:' in text:
            raise RuntimeError(f'{name} failed: {output}')
        return text

    if not (output / 'work').exists():
        run([MODELSIM / 'vlib.exe', output / 'work'], 'vlib')
    # Keep the same editable source list as the independent original-datapath bench.
    from tools.run_software_os_rtl import MODULES
    sources = [HOME / 'modules' / (name + '.v') for name in MODULES]
    sources += [HOME / 'mux_write_in_reg.v', HOME / 'integrated.v',
                HOME / 'tests/software_os_kernel_tb.v']
    run([MODELSIM / 'vlog.exe', '-work', output / 'work', '+incdir+' + str(output), *sources], 'compile')
    text = run([MODELSIM / 'vsim.exe', '-c', '-lib', output / 'work',
                'software_os_kernel_tb', '-do',
                'onerror {quit -code 1}; run -all; quit -code 0'], 'kernel', timeout=240)
    if 'PASS C_MINUS_KERNEL' not in text:
        raise RuntimeError('simulation did not report kernel acceptance')


if __name__ == '__main__':
    main()
