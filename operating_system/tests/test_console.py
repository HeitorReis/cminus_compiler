import contextlib
import io
from pathlib import Path
import tempfile
import struct
import threading
import unittest

from operating_system.build import make_manifest, write_images
from operating_system.console import main, Runtime
from operating_system.storage.microfs import MicroFS
from operating_system.transport import NackError, ProtocolError
from operating_system.services import FileHandle


class ConsoleTests(unittest.TestCase):
    def test_repeated_terminated_observation_releases_fast_restart_handles(self):
        with tempfile.TemporaryDirectory() as directory:
            fs = MicroFS(Path(directory) / "disk.img").format()

            class FastMachine:
                state = 4

                def step(self):
                    return None

                def handle_command(self, opcode, payload):
                    if opcode == 1:
                        return struct.pack("<BIi", self.state, 0, 0) * 4
                    return struct.pack("<i", 0)

            runtime = Runtime(fs, machine=FastMachine())
            released = threading.Event()
            original_release = runtime.services.release

            def release(pid):
                original_release(pid)
                if pid == 0:
                    released.set()

            runtime.services.release = release
            runtime.services.poll = lambda: False
            runtime.thread.start()
            self.assertTrue(released.wait(1))
            with runtime.lock:
                # A new run finished before the next STATUS, which still reads 4.
                runtime.services.handles[0][2] = FileHandle("orphan", 1)
                released.clear()
            self.assertTrue(released.wait(1))
            with runtime.lock:
                self.assertFalse(runtime.services.handles.get(0))
                runtime.services.handles[1][2] = FileHandle("before-reset", 1)
                runtime.machine.state = 0
                released.clear()
            self.assertTrue(released.wait(1))
            with runtime.lock:
                self.assertFalse(runtime.services.handles.get(1))
            runtime.close()

    def test_corrupt_storage_keeps_cpu_diagnostics_available(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = make_manifest([("minimal", [0x08000001], [0] * 224)])
            write_images(manifest, root)
            disk = root / "corrupt.disk"
            disk.write_bytes(b"not a valid volume")
            script = root / "commands.txt"
            script.write_text("wait 0.02\nps\nfsck\nquit\n", encoding="ascii")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--image", str(root / "manifest.json"),
                                       "--disk", str(disk), "--script", str(script)]), 0)
            text = output.getvalue()
            self.assertIn("storage unavailable", text)
            self.assertIn("TERMINATED", text)
            self.assertIn("ok=False", text)
            self.assertEqual(disk.read_bytes(), b"not a valid volume")

    def test_hardware_errors_use_oserror_without_stopping_service_worker(self):
        with tempfile.TemporaryDirectory() as directory:
            fs = MicroFS(Path(directory) / "disk.img").format()

            class FakeTransport:
                def request(self, opcode, payload):
                    raise NackError(-16, opcode, 0)

            runtime = Runtime(fs, transport=FakeTransport())
            with self.assertRaises(OSError) as error:
                runtime.request(2, b"\0")
            self.assertEqual(error.exception.errno, 16)

            def invalid(opcode, payload):
                raise ProtocolError("bad response")

            runtime.transport.request = invalid
            with self.assertRaises(OSError) as error:
                runtime.request(1)
            self.assertEqual(error.exception.errno, 5)
            runtime.close()


if __name__ == "__main__":
    unittest.main()
