"""Interactive terminal for either the model or an Arduino/FPGA connection."""

from __future__ import annotations

import argparse
import cmd
import errno
import json
import shlex
import struct
import threading
import time
from pathlib import Path

from operating_system.kernel import Machine
from operating_system.services import Services
from operating_system.storage.microfs import MicroFS, FSError


STATE_NAMES = ("UNUSED", "READY", "RUNNING", "BLOCKED", "TERMINATED")


def load_image(path: Path) -> tuple[list[list[int]], list[list[int]], list[str]]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    programs = manifest["programs"]
    words = [program["words"] for program in programs]
    data = [program["data"] for program in programs]
    names = [program["name"] for program in programs]
    return words, data, names


class Runtime:
    def __init__(self, filesystem, machine=None, transport=None, names=()):
        self.fs = filesystem
        self.machine = machine
        self.transport = transport
        self.names = list(names)
        self.lock = threading.RLock()
        self.messages = []
        self.error = None
        self.stop = threading.Event()
        self.services = Services(self.request, filesystem, self._output, self._output_bytes)
        self.thread = threading.Thread(target=self._work, name="microos-services", daemon=True)

    def request(self, opcode: int, payload: bytes = b"") -> bytes:
        with self.lock:
            if self.machine is not None:
                return self.machine.handle_command(opcode, payload)
            from operating_system.transport import NackError, TransportError
            try:
                return self.transport.request(opcode, payload)
            except NackError as exc:
                raise OSError(abs(exc.errno) or errno.EIO, str(exc)) from exc
            except TransportError as exc:
                raise OSError(errno.EIO, str(exc)) from exc

    def _output(self, pid, value):
        self.messages.append(f"[{pid}] {value}")

    def _output_bytes(self, pid, data):
        self.messages.append(f"[{pid}] {data.decode('ascii', errors='backslashreplace')}")

    def _work(self):
        while not self.stop.wait(0.002):
            try:
                with self.lock:
                    if self.machine is not None:
                        # Host polling frequency does not cause task switches.
                        for _ in range(64):
                            self.machine.step()
                    for _ in range(4):
                        self.services.poll()
                    states = self.status()
                    for pid, (state, _, _) in enumerate(states):
                        if state in (0, 4):
                            self.services.release(pid)
                    self.error = None
            except (OSError, ValueError, RuntimeError) as exc:
                self.error = str(exc)
                self.stop.wait(0.2)

    def status(self):
        payload = self.request(1)
        if len(payload) != 36:
            raise OSError("invalid status payload")
        return [struct.unpack_from("<BIi", payload, index * 9) for index in range(4)]

    def start(self, pid):
        with self.lock:
            Services._ack(self.request(2, bytes([pid])))
            self.services.release(pid)

    def close(self):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join(timeout=5)
        if self.thread.is_alive():
            raise RuntimeError("service worker did not stop")
        if self.fs.mounted:
            self.fs.flush()


class Shell(cmd.Cmd):
    prompt = "microos> "
    intro = "microOS cooperative console. Enter help for commands."

    def __init__(self, runtime):
        super().__init__()
        self.runtime = runtime

    def emptyline(self):
        pass

    def precmd(self, line):
        with self.runtime.lock:
            for message in self.runtime.messages:
                print(message)
            self.runtime.messages.clear()
        return line

    def onecmd(self, line):
        try:
            return super().onecmd(line)
        except (OSError, ValueError, IndexError, KeyError) as exc:
            print(f"error: {exc}")
            return False

    def do_ps(self, arg):
        "List process state, local PC and exit code."
        print("PID  STATE       PC    EXIT  PROGRAM")
        for pid, (state, pc, code) in enumerate(self.runtime.status()):
            name = self.runtime.names[pid] if pid < len(self.runtime.names) else "-"
            label = STATE_NAMES[state] if state < len(STATE_NAMES) else "INVALID"
            print(f"{pid:<4} {label:<11} {pc:<5} {code:<5} {name}")
        if self.runtime.error:
            print(f"service error: {self.runtime.error}")

    def do_run(self, arg):
        "run PID: start an unused or restart a terminated installed program."
        self.runtime.start(int(arg, 0))

    def do_send(self, arg):
        "send PID INTEGER: queue input for a task's input() call."
        pid, value = (int(part, 0) for part in shlex.split(arg))
        with self.runtime.lock:
            if not 0 <= pid < 4 or self.runtime.status()[pid][0] in (0, 4):
                raise ValueError("input requires an active task")
            self.runtime.services.feed_input(pid, value)

    def do_text(self, arg):
        "text PID TEXT: queue ASCII bytes for read(0, buffer, size)."
        pid, text = arg.split(maxsplit=1)
        pid = int(pid, 0)
        with self.runtime.lock:
            if not 0 <= pid < 4 or self.runtime.status()[pid][0] in (0, 4):
                raise ValueError("input requires an active task")
            self.runtime.services.feed_text(pid, text + "\n")

    def do_regs(self, arg):
        "regs PID: inspect registers, PC, dedicated link and flags."
        pid = int(arg, 0)
        values = []
        with self.runtime.lock:
            for index in range(35):
                result = self.runtime.request(3, bytes([pid, index]))
                if len(result) != 4:
                    raise OSError("invalid register response")
                values.append(struct.unpack("<I", result)[0])
        for start in range(0, 32, 4):
            print("  ".join(f"r{i:<2}=0x{values[i]:08x}" for i in range(start, start + 4)))
        print(f"PC={values[32]} LINK={values[33]} FLAGS=0x{values[34]:x}")

    def do_mem(self, arg):
        "mem PID ADDRESS COUNT: read local task memory, maximum 224 words."
        pid, address, count = (int(part, 0) for part in shlex.split(arg))
        with self.runtime.lock:
            words = self.runtime.services.read_words(pid, address, count)
        for index, value in enumerate(words, address):
            print(f"{index:03}: 0x{value:08x} ({value})")

    def do_poke(self, arg):
        "poke PID ADDRESS WORD...: write only to an inactive/blocked task."
        parts = [int(part, 0) for part in shlex.split(arg)]
        pid, address, *words = parts
        if not words:
            raise ValueError("provide at least one word")
        with self.runtime.lock:
            self.runtime.services.write_words(pid, address, words)

    def do_ls(self, arg):
        "List files in the disk image."
        with self.runtime.lock:
            for entry in self.runtime.fs.list_files():
                print(entry)

    def do_cat(self, arg):
        "cat NAME: print file bytes as UTF-8 with escaped invalid bytes."
        with self.runtime.lock:
            print(self.runtime.fs.read_file(arg.strip()).decode("utf-8", errors="backslashreplace"))

    def do_write(self, arg):
        "write NAME TEXT: create or replace a text file in the disk image."
        name, *parts = shlex.split(arg)
        if not parts:
            raise ValueError("provide a filename and text")
        text = " ".join(parts)
        with self.runtime.lock:
            if any(h.name == name for handles in self.runtime.services.handles.values() for h in handles.values()):
                raise OSError("file is open by a process")
            self.runtime.fs.write_file(name, text.encode("utf-8"))

    def do_rm(self, arg):
        "rm NAME: remove a closed file."
        name = arg.strip()
        with self.runtime.lock:
            if any(h.name == name for handles in self.runtime.services.handles.values() for h in handles.values()):
                raise OSError("file is open by a process")
            self.runtime.fs.remove(name)

    def do_mv(self, arg):
        "mv OLD NEW: rename a closed file."
        old, new = shlex.split(arg)
        with self.runtime.lock:
            if any(h.name in (old, new) for handles in self.runtime.services.handles.values() for h in handles.values()):
                raise OSError("file is open by a process")
            self.runtime.fs.rename(old, new)

    def do_fsck(self, arg):
        "Check filesystem consistency."
        with self.runtime.lock:
            print(self.runtime.fs.fsck())

    def do_mount(self, arg):
        "Validate and remount the disk after an I/O error."
        with self.runtime.lock:
            if any(self.runtime.services.handles.values()):
                raise OSError("close process file descriptors before remounting")
            self.runtime.fs.mount()

    def do_format(self, arg):
        "Explicitly erase and format the selected disk image."
        with self.runtime.lock:
            if any(self.runtime.services.handles.values()):
                raise OSError("close process file descriptors before formatting")
            self.runtime.fs.format()

    def do_wait(self, arg):
        "wait [SECONDS]: let processes progress and print pending output."
        delay = float(arg or "0.1")
        if not 0 <= delay <= 60:
            raise ValueError("wait must be between 0 and 60 seconds")
        time.sleep(delay)
        self.precmd("")

    def do_quit(self, arg):
        "Close the console and flush the disk."
        return True

    do_EOF = do_quit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=Path("operating_system/build/manifest.json"))
    parser.add_argument("--disk", type=Path, default=Path("operating_system/build/microos.disk"))
    parser.add_argument("--port", help="Arduino serial port; omit to use the Python model")
    parser.add_argument("--script", type=Path, help="run console commands from a file")
    args = parser.parse_args(argv)
    words, data, names = load_image(args.image)
    args.disk.parent.mkdir(parents=True, exist_ok=True)
    new_disk = not args.disk.exists()
    filesystem = MicroFS(args.disk)
    try:
        if new_disk:
            filesystem.format()
        else:
            filesystem.mount()
    except FSError as exc:
        # CPU/console diagnostics remain usable without a mounted disk.
        print(f"storage unavailable: {exc}; use fsck, mount or explicit format")
    stream = None
    if args.port:
        try:
            import serial
        except ImportError as exc:
            raise SystemExit("Hardware mode requires pyserial: python -m pip install pyserial") from exc
        from operating_system.transport import SerialTransport
        stream = serial.Serial(args.port, 115200, timeout=0.05, write_timeout=1)
        time.sleep(2)
        stream.reset_input_buffer()
        runtime = Runtime(filesystem, transport=SerialTransport(
            stream, timeout_exceptions=(TimeoutError, serial.SerialTimeoutException)), names=names)
    else:
        runtime = Runtime(filesystem, machine=Machine(words, data_images=data), names=names)
    try:
        runtime.thread.start()
        shell = Shell(runtime)
        if args.script:
            for line in args.script.read_text(encoding="utf-8").splitlines():
                if line.strip() and not line.lstrip().startswith("#"):
                    print(f"microos> {line}")
                    if shell.onecmd(shell.precmd(line)):
                        break
        else:
            shell.cmdloop()
    finally:
        try:
            runtime.close()
        finally:
            if stream is not None:
                stream.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
