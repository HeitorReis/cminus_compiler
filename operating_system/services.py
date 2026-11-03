"""External console/file provider; scheduling and task memory remain on FPGA."""

from __future__ import annotations

import errno
import struct
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Callable

from operating_system.storage.microfs import FSError


@dataclass
class FileHandle:
    name: str
    mode: int
    offset: int = 0


class Services:
    def __init__(self, request: Callable[[int, bytes], bytes], filesystem,
                 output: Callable[[int, int], None] | None = None,
                 output_bytes: Callable[[int, bytes], None] | None = None,
                 io_timeout: float = 30.0):
        self.request = request
        self.fs = filesystem
        self.output = output or (lambda pid, value: None)
        self.output_bytes = output_bytes or (lambda pid, data: None)
        self.io_timeout = io_timeout
        self.inputs = defaultdict(deque)
        self.console_bytes = defaultdict(deque)
        self.handles: dict[int, dict[int, FileHandle]] = defaultdict(dict)
        self.pending: dict[tuple[int, int], tuple[float, int | None, bytes]] = {}

    def feed_input(self, pid: int, value: int) -> None:
        if not 0 <= pid < 4 or not -(1 << 31) <= value < (1 << 31):
            raise ValueError("PID must be 0..3 and input must fit a signed word")
        if len(self.inputs[pid]) >= 32:
            raise OSError(errno.ENOSPC, "console input queue is full")
        self.inputs[pid].append(value)

    def feed_text(self, pid: int, text: str) -> None:
        if not 0 <= pid < 4:
            raise ValueError("PID must be 0..3")
        data = text.encode("ascii")
        if len(self.console_bytes[pid]) + len(data) > 224:
            raise OSError(errno.ENOSPC, "console byte queue is full")
        self.console_bytes[pid].extend(data)

    def read_words(self, pid: int, address: int, count: int) -> list[int]:
        self._range(pid, address, count)
        words = []
        for offset in range(0, count, 10):
            size = min(10, count - offset)
            payload = self.request(4, struct.pack("<BHB", pid, address + offset, size))
            if len(payload) != size * 4:
                raise OSError(errno.EIO, "truncated memory response")
            words.extend(struct.unpack(f"<{size}I", payload))
        return words

    def write_words(self, pid: int, address: int, words: list[int]) -> None:
        self._range(pid, address, len(words))
        if any(not 0 <= word <= 0xFFFFFFFF for word in words):
            raise OSError(errno.EINVAL, "invalid word")
        for offset in range(0, len(words), 10):
            chunk = words[offset:offset + 10]
            payload = struct.pack("<BHB", pid, address + offset, len(chunk))
            payload += struct.pack(f"<{len(chunk)}I", *chunk)
            self._ack(self.request(5, payload))

    @staticmethod
    def _range(pid: int, address: int, count: int) -> None:
        if not 0 <= pid < 4 or address < 0 or count < 0 or address + count > 224:
            raise OSError(errno.EFAULT, "outside task memory partition")

    @staticmethod
    def _ack(payload: bytes) -> None:
        if len(payload) != 4:
            raise OSError(errno.EIO, "invalid acknowledgement")
        result, = struct.unpack("<i", payload)
        if result < 0:
            raise OSError(-result, "service rejected")

    def _name(self, pid: int, address: int) -> str:
        self._range(pid, address, 1)
        words = self.read_words(pid, address, min(17, 224 - address))
        if 0 not in words:
            raise OSError(errno.EINVAL, "unterminated filename")
        words = words[:words.index(0)]
        if not words or len(words) > 16 or any(w < 32 or w > 126 for w in words):
            raise OSError(errno.EINVAL, "invalid ASCII filename")
        name = bytes(words).decode("ascii")
        if "/" in name or "\\" in name:
            raise OSError(errno.EINVAL, "subdirectories are unsupported")
        return name

    def _handle(self, pid: int, fd: int) -> FileHandle:
        try:
            return self.handles[pid][fd]
        except KeyError as exc:
            raise OSError(errno.EBADF, "invalid file descriptor") from exc

    def _execute(self, pid: int, service: int, args: tuple[int, int, int]) -> int | None:
        a, b, c = args
        if service == 3:
            return self.inputs[pid].popleft() if self.inputs[pid] else None
        if service == 4:
            value = a if a < 0x80000000 else a - 0x100000000
            self.output(pid, value)
            return 0
        if service == 5:
            if b not in (0, 1, 2):
                raise OSError(errno.EINVAL, "invalid open mode")
            fd = next((fd for fd in (2, 3) if fd not in self.handles[pid]), None)
            if fd is None:
                raise OSError(errno.EMFILE, "task file descriptor limit")
            name = self._name(pid, a)
            existing = [h for handles in self.handles.values()
                        for h in handles.values() if h.name == name]
            if existing and (b != 0 or any(h.mode != 0 for h in existing)):
                raise OSError(errno.EBUSY, "file has a conflicting open descriptor")
            if b == 1:
                self.fs.write_file(name, b"")
                data = b""
            else:
                try:
                    data = self.fs.read_file(name)
                except FSError as exc:
                    if b != 2 or exc.code != -errno.ENOENT:
                        raise
                    self.fs.write_file(name, b"")
                    data = b""
            self.handles[pid][fd] = FileHandle(name, b, len(data) if b == 2 else 0)
            return fd
        if service == 6:
            self._range(pid, b, c)
            if a == 0:
                if c == 0:
                    return 0
                queue = self.console_bytes[pid]
                if not queue:
                    return None
                words = [queue[index] for index in range(min(c, len(queue)))]
                self.write_words(pid, b, words)
                for _ in words:
                    queue.popleft()
                return len(words)
            handle = self._handle(pid, a)
            if handle.mode != 0:
                raise OSError(errno.EBADF, "descriptor is not readable")
            data = self.fs.read_file(handle.name)[handle.offset:handle.offset + c]
            self.write_words(pid, b, list(data))
            handle.offset += len(data)
            return len(data)
        if service == 7:
            self._range(pid, b, c)
            if a == 1:
                words = self.read_words(pid, b, c)
                if any(word > 255 for word in words):
                    raise OSError(errno.EINVAL, "console buffers contain bytes")
                self.output_bytes(pid, bytes(words))
                return c
            handle = self._handle(pid, a)
            if handle.mode == 0:
                raise OSError(errno.EBADF, "descriptor is not writable")
            words = self.read_words(pid, b, c)
            if any(word > 255 for word in words):
                raise OSError(errno.EINVAL, "file buffers contain bytes, one per word")
            old = self.fs.read_file(handle.name)
            offset = len(old) if handle.mode == 2 else handle.offset
            data = old[:offset] + bytes(words) + old[offset + c:]
            self.fs.write_file(handle.name, data)
            handle.offset = offset + c
            return c
        if service == 8:
            self._handle(pid, a)
            self.fs.flush()
            del self.handles[pid][a]
            return 0
        if service == 9:
            name = self._name(pid, a)
            if any(h.name == name for handles in self.handles.values() for h in handles.values()):
                raise OSError(errno.EBUSY, "file is open")
            self.fs.remove(name)
            return 0
        if service == 10:
            old, new = self._name(pid, a), self._name(pid, b)
            if any(h.name == old for handles in self.handles.values() for h in handles.values()):
                raise OSError(errno.EBUSY, "file is open")
            self.fs.rename(old, new)
            return 0
        raise OSError(errno.ENOSYS, "unsupported external service")

    @staticmethod
    def _target_errno(number: int | None) -> int:
        # POSIX target ABI; Windows socket errno constants use another range.
        mapping = {errno.ETIMEDOUT: 110, errno.ENOSYS: 38,
                   errno.EWOULDBLOCK: 11, errno.ECONNRESET: 104,
                   errno.ECONNREFUSED: 111, errno.ENOTCONN: 107}
        return mapping.get(number, number if number and 0 < number < 256 else errno.EIO)

    def poll(self) -> bool:
        event = self.request(7, b"")
        if not event:
            self.pending.clear()
            return False
        if len(event) != 16:
            raise OSError(errno.EIO, "invalid event payload")
        pid, token, service, a, b, c = struct.unpack("<BBHIII", event)
        if pid >= 4:
            raise OSError(errno.EIO, "invalid event PID")
        key = pid, token
        self.pending = {k: v for k, v in self.pending.items() if k[0] != pid or k == key}
        previous = self.pending.get(key)
        if previous is not None and previous[2] != event:
            previous = None
        started, result, _ = previous or (time.monotonic(), None, event)
        if result is None:
            try:
                result = self._execute(pid, service, (a, b, c))
            except FSError as exc:
                result = exc.code
            except OSError as exc:
                result = -self._target_errno(exc.errno)
            except (ValueError, UnicodeError):
                result = -errno.EINVAL
        if result is None and time.monotonic() - started >= self.io_timeout:
            result = -110
        # Preserve a completed side effect across an uncertain COMPLETE reply.
        self.pending[key] = started, result, event
        if result is None:
            return False
        self._ack(self.request(6, struct.pack("<BBi", pid, token, result)))
        self.pending.pop(key, None)
        return True

    def release(self, pid: int) -> None:
        self.handles.pop(pid, None)
        self.inputs.pop(pid, None)
        self.console_bytes.pop(pid, None)
        self.pending = {key: item for key, item in self.pending.items() if key[0] != pid}
