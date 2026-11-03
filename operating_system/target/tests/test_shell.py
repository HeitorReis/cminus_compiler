"""Exercise shell policy as compiled C-minus instructions, never Python commands."""

from pathlib import Path
import tempfile
import unittest

from operating_system.target import build
from operating_system.target.model import BenchPeripheral, CPU
from operating_system.target.verify import advance, values


class StackCheckedCPU(CPU):
    """Check observed stack bounds during real compiled call chains."""
    def step(self):
        super().step()
        sp, fp = self.registers[29], self.registers[31]
        for low, high in [(1024, 1279), (1280, 1535), (1536, 1791), (1792, 2047)]:
            if low <= fp <= high and not low <= sp <= high:
                raise AssertionError(f'stack escaped partition: SP={sp}, FP={fp}')


class CompiledShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix='cminus-shell-tests-')
        cls.manifest = build.build_image(
            [build.ROOT / 'operating_system/target/kernel.cm'], cls.directory.name,
            console='shell')

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def boot(self, blocks='empty'):
        blocks = [bytes(64) for _ in range(7)] if blocks == 'empty' else blocks
        self.peripheral = BenchPeripheral(blocks)
        self.cpu = StackCheckedCPU(self.manifest, self.peripheral)
        self.advance_to_input()
        return self.peripheral.text.decode('ascii')

    def advance_to_input(self):
        advance(self.cpu, lambda: 2 in self.peripheral.waiting or
                values(self.cpu, self.manifest, 'state', 3) == [4, 4, 4], budget=1500000)

    def line(self, text):
        start = len(self.peripheral.text)
        self.peripheral.feed_line(2, text)
        self.advance_to_input()
        return self.peripheral.text[start:].decode('ascii')

    def file_bytes(self, name):
        blocks = self.peripheral.blocks
        for slot in range(4):
            record = blocks[0][slot * 10:slot * 10 + 10]
            if record[9] and record[:8].split(b'\0')[0] == name.encode('ascii'):
                return bytes(blocks[slot + 1][:record[8]])
        return None

    def make_file(self, name='a', text='hello'):
        self.assertIn('nano .w save .q cancel .c clear', self.line('nano ' + name))
        self.line(text)
        self.assertEqual(self.line('.w'), 'ok\n/$ ')

    def test_readline_blocks_only_shell_and_original_peers_preserve_context(self):
        self.assertEqual(self.boot(), 'microOS C- shell v2\nok\n/$ ')
        advance(self.cpu, lambda: values(self.cpu, self.manifest, 'state', 3) == [4, 4, 3])
        self.assertEqual(self.peripheral.outputs,
                         [(0, 1), (1, 101), (0, 2), (1, 102),
                          (0, 3), (1, 103), (0, 4), (1, 104)])
        self.assertEqual(self.line('ps'), '0 4\n1 4\n2 2\nok\n/$ ')
        self.assertEqual(self.line('exit'), 'bye\n')
        self.assertEqual(values(self.cpu, self.manifest, 'state', 3), [4, 4, 4])

    def test_files_copy_rename_remove_and_reboot_use_only_raw_blocks(self):
        self.boot()
        self.make_file()
        self.assertEqual(self.file_bytes('a'), b'hello\n')
        self.assertEqual(self.line('ls'), 'a 6\nok\n/$ ')
        self.assertEqual(self.line('cat a'), 'hello\n\nok\n/$ ')
        self.assertEqual(self.line('cp a b'), 'ok\n/$ ')
        self.assertEqual(self.line('mv b c'), 'ok\n/$ ')
        self.assertEqual(self.line('rm a'), 'ok\n/$ ')
        blocks = self.peripheral.blocks
        self.boot(blocks)
        self.assertEqual(self.line('ls'), 'c 6\nok\n/$ ')
        self.assertEqual(self.line('cat c'), 'hello\n\nok\n/$ ')
        self.assertIn('err -2', self.line('cat a'))

    def test_editor_cancel_and_copy_confirmation_do_not_mutate_files(self):
        self.boot()
        self.make_file()
        self.line('nano a'); self.line('.c'); self.line('changed')
        self.assertEqual(self.line('.q'), 'ok\n/$ ')
        self.assertEqual(self.file_bytes('a'), b'hello\n')
        self.line('nano x'); self.line('discarded'); self.line('.q')
        self.assertIsNone(self.file_bytes('x'))
        self.make_file('b', 'other')
        self.assertEqual(self.line('cp a b'), 'confirm 12345\n')
        self.assertIn('err -22', self.line('no'))
        self.assertEqual(self.file_bytes('b'), b'other\n')
        self.line('cp a b')
        self.assertEqual(self.line('12345'), 'ok\n/$ ')
        self.assertEqual(self.file_bytes('b'), b'hello\n')
        self.assertIn('err -17', self.line('mv a b'))
        self.assertIn('err -22', self.line('cp a a'))

    def test_blank_volume_requires_explicit_valid_confirmation(self):
        self.assertIn('err -5', self.boot(None))
        self.assertIsNone(self.peripheral.blocks)
        self.assertIn('err -5', self.line('ls'))
        self.assertEqual(self.line('format'), 'confirm 12345\n')
        self.assertIn('err -22', self.line('12344'))
        self.assertIsNone(self.peripheral.blocks)
        self.line('format')
        self.assertEqual(self.line('12345'), 'ok\n/$ ')
        self.make_file()
        self.line('format'); self.line('cancel')
        self.assertEqual(self.file_bytes('a'), b'hello\n')

    def test_resource_limits_and_rejected_input_leave_console_usable(self):
        self.boot()
        for line in ['cat', 'ls extra', 'cat a b', 'nano toolong8', 'CAT a',
                     'cat a b c', 'ls ' + 'x' * 64, b'ls\x00', 'mem 63 2',
                     'mem -1 1', 'mem 0 17']:
            self.assertIn('err -22', self.line(line), line)
        self.assertIn('err -38', self.line('bad'))
        self.assertIn('err -95', self.line('cd folder'))
        for root in ['/', '.', '..']:
            self.assertEqual(self.line('cd ' + root), 'ok\n/$ ')
        self.assertEqual(self.line('pwd'), '/\nok\n/$ ')
        self.line('nano a')
        self.line('x' * 63)  # + newline = exactly 64 bytes
        self.assertIn('err -28', self.line('overflow'))
        self.line('.w')
        self.assertEqual(self.file_bytes('a'), b'x' * 63 + b'\n')
        for name in ['b', 'c', 'd']:
            self.make_file(name)
        self.line('nano e'); self.line('fifth')
        failed = self.line('.w')
        self.assertIn('err -28', failed)
        self.assertTrue(failed.endswith('> '), failed)
        self.assertEqual(bytes(values(self.cpu, self.manifest, 'filedata', 6)), b'fifth\n')
        self.assertIsNone(self.file_bytes('e'))
        self.line('.q')
        self.assertEqual(self.line('rm b'), 'ok\n/$ ')
        self.make_file('e')

    def test_bounded_memory_saved_registers_and_image_limits(self):
        self.boot()
        self.assertEqual(self.line('mem 0 2'), '0 0\n1 0\nok\n/$ ')
        output = self.line('regs')
        lines = output.splitlines()
        self.assertEqual(len(lines), 37)
        self.assertEqual([int(line.split()[0]) for line in lines[:35]], list(range(35)))
        self.assertEqual(self.manifest['rom_depth'], 8192)
        self.assertLessEqual(self.manifest['rom_words_used'], 8192)
        self.assertLessEqual(self.manifest['data_words_used'], 1024)
        self.assertEqual(self.manifest['console'], 'shell')

    def test_old_firmware_is_detected_before_text_and_disk_commands(self):
        class OlderPeripheral(BenchPeripheral):
            def _execute(self, packet):
                if (packet[0] >> 16) & 255 == 8:
                    self.commands.append(tuple(packet))
                    self._reply(packet[0], -22)
                else:
                    super()._execute(packet)
        peripheral = OlderPeripheral([bytes(64) for _ in range(7)])
        cpu = StackCheckedCPU(self.manifest, peripheral)
        advance(cpu, lambda: values(cpu, self.manifest, 'state', 3) == [4, 4, 4])
        self.assertIn((2, -95), peripheral.outputs)
        self.assertFalse(peripheral.text)
        self.assertEqual({(packet[0] >> 16) & 255 for packet in peripheral.commands}, {2, 8})

    def test_busy_prompt_yields_and_retries_without_duplicate_prompt_or_data_loss(self):
        class BusyPromptPeripheral(BenchPeripheral):
            busy_count = 2
            def _execute(self, packet):
                if (packet[0] >> 16) & 255 == 9 and self.busy_count:
                    self.busy_count -= 1
                    self.commands.append(tuple(packet))
                    self._reply(packet[0], -16)
                else:
                    super()._execute(packet)
        peripheral = BusyPromptPeripheral([bytes(64) for _ in range(7)])
        cpu = StackCheckedCPU(self.manifest, peripheral)
        advance(cpu, lambda: 2 in peripheral.waiting, budget=1000000)
        self.assertEqual(bytes(peripheral.text), b'microOS C- shell v2\nok\n/$ ')
        self.assertEqual(peripheral.busy_count, 0)
        self.assertIn((0, 4), peripheral.outputs)
        peripheral.feed_line(2, 'pwd')
        advance(cpu, lambda: 2 in peripheral.waiting, budget=1000000)
        self.assertTrue(bytes(peripheral.text).endswith(b'/\nok\n/$ '))

    def test_text_error_terminates_shell_without_busy_loop_or_file_changes(self):
        class FailedTextPeripheral(BenchPeripheral):
            def _execute(self, packet):
                if (packet[0] >> 16) & 255 == 7:
                    self.commands.append(tuple(packet))
                    self._reply(packet[0], -5)
                else:
                    super()._execute(packet)
        peripheral = FailedTextPeripheral([bytes(64) for _ in range(7)])
        cpu = StackCheckedCPU(self.manifest, peripheral)
        advance(cpu, lambda: values(cpu, self.manifest, 'state', 3) == [4, 4, 4])
        self.assertFalse(peripheral.text)
        self.assertTrue(all(not any(block) for block in peripheral.blocks))
        self.assertEqual(sum((packet[0] >> 16) & 255 == 7 for packet in peripheral.commands), 1)


if __name__ == '__main__':
    unittest.main()
