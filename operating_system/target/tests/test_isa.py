import unittest

from operating_system.target.build import BACKEND
from assembler import FullCode
from operating_system.target.model import CPU, BenchPeripheral


def machine(source, data=None, peripheral=None):
    code = FullCode(source, software_os=True)
    if code.response != '-> Success':
        raise AssertionError(code.response)
    return CPU({'words': code.text_words, 'data': data or [0] * 2048}, peripheral)


class SoftwareISATests(unittest.TestCase):
    def test_available_distinguishes_empty_from_a_real_minus_one_word(self):
        peripheral = BenchPeripheral()
        cpu = machine(['avail: r1', 'avail: r2', 'rx: r3', 'avail: r4', 'ret:'],
                      peripheral=peripheral)
        cpu.step()
        self.assertEqual(cpu.registers[1], 0)
        peripheral.outgoing.append(0xFFFFFFFF)
        cpu.run(3)
        self.assertEqual(cpu.registers[2:5], [1, 0xFFFFFFFF, 0])

    def test_original_arithmetic_memory_and_branch_still_execute(self):
        cpu = machine(['movi: r1 = 90', 'movi: r2 = 7', 'store: [r1] = r2',
                       'load: r3 = [r1]', 'subis: r4 = r3, 8', 'bilt: done',
                       'movi: r3 = 99', 'done:', 'ret:'])
        cpu.run(7)
        self.assertEqual(cpu.memory[90], 7)
        self.assertEqual(cpu.registers[3:5], [7, 0xFFFFFFFF])
        self.assertEqual(cpu.flags, [0, 1, 0, 0])

    def test_extensions_are_explicit_and_have_original_register_fields(self):
        code = FullCode(['ctx: r1, r2', 'rx: r3', 'tx: r4, r5'], software_os=True)
        self.assertEqual(code.response, '-> Success')
        self.assertEqual(code.text_words, [0x08100440, 0x08218000, 0x08321400])
        for text in ['ctx: r1, r2', 'rx: r0', 'tx: r0, r1']:
            self.assertIn('Error', FullCode([text]).response)
        for text in ['sys: 0', 'ctxi: r1, r2', 'rx: r32', 'tx: r0']:
            self.assertIn('Error', FullCode([text], software_os=True).response)

    def test_context_switch_saves_and_restores_every_register_pc_link_flags(self):
        cpu = machine(['ctx: r1, r2', 'ret:'])
        cpu.registers = [index * 17 for index in range(32)]
        cpu.registers[1:3] = [100, 200]
        expected = cpu.registers.copy()
        cpu.flags, cpu.link = [0, 1, 0, 0], 19
        cpu.memory[200:235] = [*range(32), 1, 55, 1]
        cpu.step()
        self.assertEqual(cpu.memory[100:135], expected + [1, 19, 2])
        self.assertEqual(cpu.registers, list(range(32)))
        self.assertEqual((cpu.pc, cpu.link, cpu.flags), (1, 55, [1, 0, 0, 0]))

    def test_rx_never_blocks_cpu_and_tx_uses_word_queue(self):
        peripheral = BenchPeripheral()
        cpu = machine(['rx: r3', 'tx: r4, r5', 'ret:'], peripheral=peripheral)
        cpu.step()
        self.assertEqual(cpu.registers[3], 0xFFFFFFFF)
        cpu.registers[5] = 123
        cpu.step()
        self.assertEqual(cpu.registers[4], 1)
        self.assertEqual(cpu.pc, 2)

    def test_invalid_context_does_not_mutate_memory(self):
        for save, load in [(2030, 100), (100, 2030), (100, 110)]:
            with self.subTest(save=save, load=load):
                cpu = machine(['ctx: r1, r2', 'ret:'])
                cpu.registers[1:3] = [save, load]
                before = cpu.memory.copy()
                cpu.step()
                self.assertEqual(cpu.memory, before)
                self.assertEqual(cpu.registers[0], 0xFFFFFFF2)
                self.assertEqual(cpu.pc, 1)


if __name__ == '__main__':
    unittest.main()
