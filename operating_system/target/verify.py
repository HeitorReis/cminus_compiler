"""Acceptance of compiled C-minus instructions; Python only drives the bench."""

import argparse
import json
from pathlib import Path

from .model import CPU, BenchPeripheral


def values(cpu, manifest, name, count=1):
    address = manifest['data_labels']['var_' + name]
    return cpu.memory[address:address + count]


def advance(cpu, predicate, budget=300000):
    for _ in range(budget):
        if predicate():
            return
        cpu.step()
    raise AssertionError(f'acceptance condition not reached; PC={cpu.pc}, steps={cpu.steps}')


def verify(manifest):
    if manifest.get('profile') != 'software-os':
        raise ValueError('expected a compiled software-os kernel image')
    peripheral = BenchPeripheral([bytes(64) for _ in range(7)])
    cpu = CPU(manifest, peripheral)
    advance(cpu, lambda: values(cpu, manifest, 'state', 3) == [4, 4, 3])
    peers = {pid: [value for owner, value in peripheral.outputs if owner == pid]
             for pid in (0, 1)}
    assert peers == {0: [1, 2, 3, 4], 1: [101, 102, 103, 104]}, peers
    assert 2 in peripheral.waiting, 'task2 must be waiting for an input request'
    assert len(cpu.switches) >= 10
    blocked_step = cpu.steps
    peripheral.feed_input(2, 65)
    advance(cpu, lambda: (2, 700) in peripheral.outputs and 2 in peripheral.waiting)
    assert peripheral.blocks[1][0] == 65, 'C-minus file_write did not reach the raw block device'
    peripheral.feed_input(2, 0)
    advance(cpu, lambda: values(cpu, manifest, 'state', 3) == [4, 4, 4])
    first_outputs = [value for pid, value in peripheral.outputs if pid == 2]
    assert first_outputs == [0, 0, 1, 700], first_outputs

    # Reset the CPU and kernel RAM, preserving only the simulated EEPROM bytes.
    reboot_peripheral = BenchPeripheral(peripheral.blocks)
    reboot = CPU(manifest, reboot_peripheral)
    reboot_peripheral.feed_input(2, 66)
    advance(reboot, lambda: (2, 700) in reboot_peripheral.outputs and 2 in reboot_peripheral.waiting)
    second_outputs = [value for pid, value in reboot_peripheral.outputs if pid == 2]
    assert second_outputs == [0, 1, 65, 1, 700], second_outputs
    assert reboot_peripheral.blocks[1][0] == 66

    # Unformatted device must report errors, not silently format itself.
    blank = BenchPeripheral()
    blank_cpu = CPU(manifest, blank)
    blank.feed_input(2, 65)
    advance(blank_cpu, lambda: (2, 700) in blank.outputs and 2 in blank.waiting)
    assert blank.blocks is None
    assert [value for pid, value in blank.outputs if pid == 2][:2] == [-5, -5]
    for value in (2, 12345, 1, 67, 0):
        blank.feed_input(2, value)
    advance(blank_cpu, lambda: values(blank_cpu, manifest, 'state', 3) == [4, 4, 4])
    assert blank.blocks[1][0] == 67

    signed = BenchPeripheral([bytes(64) for _ in range(7)])
    signed_cpu = CPU(manifest, signed)
    signed.feed_input(2, -1)
    advance(signed_cpu, lambda: (2, 700) in signed.outputs and 2 in signed.waiting)
    assert [value for pid, value in signed.outputs if pid == 2] == [0, -22, 700]
    assert values(signed_cpu, manifest, 'broken') == [0], 'input -1 was confused with an empty FIFO'
    signed.feed_input(2, 0)
    advance(signed_cpu, lambda: values(signed_cpu, manifest, 'state', 3) == [4, 4, 4])
    return {
        'status': 'PASS', 'kernel': 'compiled C-minus, one CPU architectural context',
        'python_role': 'instruction/peripheral test bench only',
        'rom_words_used': manifest['rom_words_used'],
        'static_words_used': manifest['data_words_used'],
        'peer_outputs_before_input': peers, 'blocked_until_step': blocked_step,
        'first_boot_outputs': first_outputs, 'second_boot_outputs': second_outputs,
        'context_transfers': len(cpu.switches), 'steps_first_boot': cpu.steps,
        'persistent_byte_after_reboot': 66, 'explicit_format_of_blank_device': True,
        'minus_one_input_preserves_stream': True,
        'physical_hardware_tested': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=Path('operating_system/target/build/manifest.json'))
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = verify(json.loads(args.image.read_text(encoding='utf-8')))
    text = json.dumps(result, indent=2) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding='utf-8')
    print(text, end='')


if __name__ == '__main__':
    main()
