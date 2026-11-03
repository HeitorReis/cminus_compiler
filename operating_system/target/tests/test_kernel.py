from pathlib import Path
import tempfile
import unittest

from operating_system.target import build
from operating_system.target.verify import verify
from operating_system.target.verify import advance, values
from operating_system.target.model import CPU, BenchPeripheral


class CompiledKernelTests(unittest.TestCase):
    def test_concurrent_bulk_responses_remain_owned_by_their_pid(self):
        source = build.compose_sources([build.ROOT / 'operating_system/target/kernel.cm'])
        start = source.index('void task0(void)')
        end = source.index('/* Report previous contents')
        source = source[:start] + source[end:]
        start, end = source.index('void task2(void)'), source.index('void init_context(')
        tasks = '''
void task0(void) {
    output(request(3, 1)); yield();
    output(rxdata[0]); output(rxdata[63]); task_exit();
}
void task1(void) {
    output(request(3, 2)); yield();
    output(rxdata[64]); output(rxdata[127]); task_exit();
}
void task2(void) {
    output(request(6, 0)); yield();
    output(rxdata[128]); output(rxdata[190]); output(rxdata[191]); task_exit();
}
'''
        source = source[:start] + tasks + source[end:]
        with tempfile.TemporaryDirectory(prefix='cminus-bulk-ownership-') as directory:
            fixture = Path(directory) / 'bulk.cm'
            fixture.write_text(source, encoding='ascii')
            manifest = build.build_image([fixture], directory, rom_depth=8192)
        peripheral = BenchPeripheral([bytes(64), bytes([17] * 64), bytes([34] * 64),
                                      *[bytes(64) for _ in range(4)]])
        peripheral.feed_line(2, 'z' * 63)
        cpu = CPU(manifest, peripheral)
        advance(cpu, lambda: values(cpu, manifest, 'state', 3) == [4, 4, 4])
        outputs = {pid: [word for owner, word in peripheral.outputs if owner == pid]
                   for pid in range(3)}
        self.assertEqual(outputs, {0: [0, 17, 17], 1: [0, 34, 34], 2: [0, 122, 122, 0]})

    def test_file_api_limits_busy_rename_remove_and_readback(self):
        source = build.compose_sources([Path(build.ROOT) / 'operating_system/target/kernel.cm'])
        start, end = source.index('void task2(void)'), source.index('void init_context(')
        task = '''
void task2(void) {
    int fd; int i;
    output(fs_mount());
    i = 0;
    while (i < 8) { filename[i] = 0; newname[i] = 0; i = i + 1; }
    filename[0] = 65; newname[0] = 66;
    fd = file_open(filename, 1); output(fd);
    output(file_read(0 - 1, filedata, 1));
    output(file_write(fd, filedata, 65));
    filedata[0] = 90; output(file_write(fd, filedata, 1));
    output(file_remove(filename)); output(file_rename(filename, newname));
    output(file_close(fd)); output(file_rename(filename, newname));
    output(file_open(filename, 0));
    fd = file_open(newname, 0); output(fd);
    output(file_read(fd, filedata, 1)); output(filedata[0]);
    output(file_close(fd)); output(file_remove(newname));
    output(file_open(newname, 0)); task_exit();
}
'''
        with tempfile.TemporaryDirectory(prefix='cminus-kernel-api-') as directory:
            fixture = Path(directory) / 'api.cm'
            fixture.write_text(source[:start] + task + source[end:], encoding='ascii')
            # This expanded test task is not the 4096-word production image.
            manifest = build.build_image([fixture], directory, rom_depth=8192)
        peripheral = BenchPeripheral([bytes(64) for _ in range(7)])
        cpu = CPU(manifest, peripheral)
        advance(cpu, lambda: values(cpu, manifest, 'state', 3) == [4, 4, 4])
        outputs = [word for pid, word in peripheral.outputs if pid == 2]
        self.assertEqual(outputs, [0, 0, -9, -22, 1, -16, -16, 0, 0, -2,
                                  0, 1, 90, 0, 0, -2])

    def test_scheduling_blocking_files_reboot_and_explicit_format(self):
        source = Path(build.ROOT) / 'operating_system/target/kernel.cm'
        with tempfile.TemporaryDirectory(prefix='cminus-kernel-acceptance-') as directory:
            manifest = build.build_image([source], directory)
        result = verify(manifest)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['persistent_byte_after_reboot'], 66)
        self.assertFalse(result['physical_hardware_tested'])


if __name__ == '__main__':
    unittest.main()
