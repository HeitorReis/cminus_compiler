import errno
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from operating_system.kernel import Machine
from operating_system.services import Services
from operating_system.storage.microfs import MicroFS


def syscall(number):
    return (2 << 26) | number


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.fs = MicroFS(Path(self.temporary.name) / "disk.img").format()
        self.machine = Machine([[syscall(3)], [syscall(3)]])
        self.output = []
        self.service = Services(self.machine.handle_command, self.fs,
                                lambda pid, value: self.output.append((pid, value)))
        # Both callers wait; memory diagnostics must not race running tasks.
        self.machine.step()
        self.machine.step()

    def tearDown(self):
        self.temporary.cleanup()

    def name(self, pid, name="sample"):
        self.service.write_words(pid, 64, list(name.encode("ascii")) + [0])
        return 64

    def test_multiword_file_round_trip_and_remount(self):
        fd = self.service._execute(0, 5, (self.name(0), 1, 0))
        payload = bytes(range(100))
        self.service.write_words(0, 100, list(payload))
        self.assertEqual(self.service._execute(0, 7, (fd, 100, 100)), 100)
        self.assertEqual(self.service._execute(0, 8, (fd, 0, 0)), 0)
        self.fs.mount()
        fd = self.service._execute(0, 5, (64, 0, 0))
        self.assertEqual(self.service._execute(0, 6, (fd, 100, 100)), 100)
        self.assertEqual(self.service.read_words(0, 100, 100), list(payload))
        self.assertTrue(self.fs.fsck().ok)

    def test_descriptors_owned_by_task_and_open_conflicts(self):
        fd = self.service._execute(0, 5, (self.name(0), 1, 0))
        with self.assertRaises(OSError) as error:
            self.service._execute(1, 7, (fd, 100, 1))
        self.assertEqual(error.exception.errno, errno.EBADF)
        with self.assertRaises(OSError) as error:
            self.service._execute(1, 5, (self.name(1), 1, 0))
        self.assertEqual(error.exception.errno, errno.EBUSY)
        self.service.release(0)
        self.assertEqual(self.service._execute(1, 5, (64, 0, 0)), 2)

    def test_two_handle_limit_has_no_truncation_side_effect(self):
        self.service._execute(0, 5, (self.name(0, "one"), 1, 0))
        self.service._execute(0, 5, (self.name(0, "two"), 1, 0))
        self.fs.write_file("three", b"keep")
        self.name(0, "three")
        with self.assertRaises(OSError) as error:
            self.service._execute(0, 5, (64, 1, 0))
        self.assertEqual(error.exception.errno, errno.EMFILE)
        self.assertEqual(self.fs.read_file("three"), b"keep")

    def test_memory_and_buffer_limits(self):
        with self.assertRaises(OSError):
            self.service.read_words(0, 220, 5)
        fd = self.service._execute(0, 5, (self.name(0), 1, 0))
        self.service.write_words(0, 100, [256])
        with self.assertRaises(OSError) as error:
            self.service._execute(0, 7, (fd, 100, 1))
        self.assertEqual(error.exception.errno, errno.EINVAL)
        self.assertEqual(self.fs.read_file("sample"), b"")

    def test_input_completes_one_blocked_task(self):
        self.service.feed_input(0, -7)
        # EVENT rotates; either PID may be reported first.
        for _ in range(4):
            self.service.poll()
        self.assertEqual(self.machine.tasks[0].registers[0], 0xFFFFFFF9)
        self.assertEqual(self.machine.tasks[1].state, 3)

    def test_output_side_effect_is_not_repeated_after_uncertain_ack(self):
        event = struct.pack("<BBHIII", 0, 1, 4, 123, 0, 0)
        attempts = []

        def request(opcode, payload):
            if opcode == 7:
                return event
            if opcode == 6:
                attempts.append(payload)
                if len(attempts) == 1:
                    raise OSError(errno.ETIMEDOUT, "completion acknowledgement lost")
                return struct.pack("<i", 0)
            raise AssertionError(opcode)

        self.service.request = request
        with self.assertRaises(OSError):
            self.service.poll()
        self.assertTrue(self.service.poll())
        self.assertEqual(self.output, [(0, 123)])
        self.assertEqual(attempts[0], attempts[1])

    def test_ascii_console_read_blocks_until_data(self):
        self.assertIsNone(self.service._execute(0, 6, (0, 100, 4)))
        self.service.feed_text(0, "test")
        self.assertEqual(self.service._execute(0, 6, (0, 100, 4)), 4)
        self.assertEqual(self.service.read_words(0, 100, 4), list(b"test"))

    def test_filename_with_space_round_trip(self):
        fd = self.service._execute(0, 5, (self.name(0, "my file"), 1, 0))
        self.service._execute(0, 8, (fd, 0, 0))
        self.assertEqual(self.fs.read_file("my file"), b"")
        self.assertEqual(self.service._execute(0, 9, (64, 0, 0)), 0)

    def test_append_retry_does_not_duplicate_data_or_offset(self):
        self.fs.write_file("sample", b"A")
        fd = self.service._execute(0, 5, (self.name(0), 2, 0))
        self.service.write_words(0, 100, [66])
        event = struct.pack("<BBHIII", 0, 10, 7, fd, 100, 1)
        original = self.service.request
        completed = []

        def request(opcode, payload):
            if opcode == 7:
                return event
            if opcode == 6:
                completed.append(payload)
                if len(completed) == 1:
                    raise OSError(errno.ETIMEDOUT, "lost COMPLETE acknowledgement")
                return struct.pack("<i", 0)
            return original(opcode, payload)

        self.service.request = request
        with self.assertRaises(OSError):
            self.service.poll()
        self.service.poll()
        self.assertEqual(self.fs.read_file("sample"), b"AB")
        self.assertEqual(self.service.handles[0][fd].offset, 2)
        self.assertEqual(completed[0], completed[1])

    def test_timeout_uses_target_errno_on_windows_and_posix(self):
        completed = []

        def request(opcode, payload):
            if opcode == 7:
                return struct.pack("<BBHIII", 0, 2, 3, 0, 0, 0)
            completed.append(struct.unpack("<BBi", payload))
            return struct.pack("<i", 0)

        self.service.request = request
        with patch("operating_system.services.time.monotonic", side_effect=[0.0, 31.0]):
            self.assertTrue(self.service.poll())
        self.assertEqual(completed, [(0, 2, -110)])
        self.assertEqual(self.service._target_errno(errno.ETIMEDOUT), 110)
        self.assertEqual(self.service._target_errno(errno.ENOSYS), 38)


if __name__ == "__main__":
    unittest.main()
