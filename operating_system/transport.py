"""microOS v1 binary USB transport; the Arduino performs SPI command/POLL.

The stream must implement read(size), write(bytes), and a mutable timeout
honored by read. A mutable write_timeout, when provided, bounds writes too.
Requests are serialized, including when a PC file/service thread shares the
connection. Timeouts never close the stream or the PC terminal. No disk or SD
logic belongs in this bridge; file services remain in the PC provider.
"""

from dataclasses import dataclass
import math
import struct
import threading
import time


SYNC = b"\xa5\x5a"
VERSION = 1
MAX_PAYLOAD = 48
MAX_FRAME = 8 + MAX_PAYLOAD
POLL = 0x00
NACK = 0xFF


def crc16(data: bytes) -> int:
    """CRC16-CCITT-FALSE: polynomial 0x1021, initial 0xffff, no reflection."""
    crc = 0xFFFF
    for value in data:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    return crc


@dataclass(frozen=True)
class Frame:
    opcode: int
    sequence: int
    payload: bytes = b""

    def __post_init__(self):
        for name in ("opcode", "sequence"):
            value = getattr(self, name)
            if not isinstance(value, int) or not 0 <= value <= 255:
                raise ValueError(f"{name} must be an unsigned byte")
        if not isinstance(self.payload, (bytes, bytearray, memoryview)):
            raise TypeError("payload must be bytes-like")
        payload = bytes(self.payload)
        if len(payload) > MAX_PAYLOAD:
            raise ValueError("payload exceeds 48 bytes")
        object.__setattr__(self, "payload", payload)

    def encode(self) -> bytes:
        body = bytes((VERSION, self.opcode, self.sequence, len(self.payload)))
        body += self.payload
        return SYNC + body + struct.pack("<H", crc16(body))


class FrameDecoder:
    """Incremental decoder with at most 56 retained bytes.

    Noise, bad versions, oversize lengths and CRC failures resynchronize one
    byte at a time, preserving any next sync. A plausible incomplete frame is
    retained until more bytes arrive or reset() marks an idle gap/timeout.
    Sync bytes (even a complete encoded frame) are legal inside a payload, so
    prematurely preferring a nested sync would corrupt valid fragmentation.
    """

    def __init__(self):
        self._buffer = bytearray()

    def reset(self) -> None:
        """Discard a truncated frame at a known transport boundary or gap."""
        self._buffer.clear()

    def feed(self, data: bytes) -> list[Frame]:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("data must be bytes-like")
        frames = []
        for value in data:
            self._buffer.append(value)
            while self._buffer:
                if self._buffer[0] != SYNC[0]:
                    del self._buffer[0]
                    continue
                if len(self._buffer) < 2:
                    break
                if self._buffer[1] != SYNC[1]:
                    del self._buffer[0]
                    continue
                if len(self._buffer) < 3:
                    break
                if self._buffer[2] != VERSION:
                    del self._buffer[0]
                    continue
                if len(self._buffer) < 6:
                    break
                length = self._buffer[5]
                if length > MAX_PAYLOAD:
                    del self._buffer[0]
                    continue
                size = 8 + length
                if len(self._buffer) < size:
                    break
                expected = int.from_bytes(self._buffer[size - 2:size], "little")
                if crc16(self._buffer[2:size - 2]) != expected:
                    del self._buffer[0]
                    continue
                frames.append(Frame(self._buffer[3], self._buffer[4],
                                    bytes(self._buffer[6:size - 2])))
                del self._buffer[:size]
        return frames


class TransportError(Exception):
    """A transport or response protocol error."""


class TransportTimeout(TransportError, TimeoutError):
    pass


class ProtocolError(TransportError):
    pass


class SequenceMismatchError(ProtocolError):
    pass


class NackError(TransportError):
    def __init__(self, errno: int, opcode: int, sequence: int):
        self.errno = errno
        self.opcode = opcode
        self.sequence = sequence
        super().__init__(f"NACK errno={errno} for opcode=0x{opcode:02x} "
                         f"sequence={sequence}")


class SerialTransport:
    """One command in flight, bounded retries with the SAME sequence/frame.

    FPGA owns deduplication: replaying a command must not repeat side effects.
    The firmware polls internally and forwards the prepared response over USB.
    EVENT (0x07) queries pending services; there is no unsolicited event reader.
    retries is the number of additional attempts, in the range 0..255.
    """

    def __init__(self, stream, timeout: float = 0.5, retries: int = 2,
                 initial_sequence: int = 0, *, timeout_exceptions=(TimeoutError,)):
        if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        if not isinstance(retries, int) or not 0 <= retries <= 255:
            raise ValueError("retries must be in 0..255")
        Frame(0, initial_sequence)
        if not callable(getattr(stream, "read", None)) or not callable(getattr(stream, "write", None)):
            raise TypeError("stream must provide read and write")
        if not hasattr(stream, "timeout"):
            raise TypeError("stream must provide a mutable read timeout")
        if not isinstance(timeout_exceptions, tuple) or not timeout_exceptions or any(
                not isinstance(error, type) or not issubclass(error, Exception)
                for error in timeout_exceptions):
            raise TypeError("timeout_exceptions must be a nonempty tuple of exception classes")
        self.stream = stream
        self.timeout = float(timeout)
        self.retries = retries
        self._sequence = initial_sequence
        self._decoder = FrameDecoder()
        self._lock = threading.Lock()
        self._timeout_exceptions = timeout_exceptions

    @classmethod
    def connect(cls, port: str, *, baudrate: int = 115200,
                timeout: float = 0.5, retries: int = 2):
        """Open a real port; pyserial is optional for injected streams."""
        try:
            import serial
        except ImportError as error:
            raise TransportError("Real serial ports require optional pyserial") from error
        stream = serial.Serial(port, baudrate=baudrate, timeout=timeout,
                               write_timeout=timeout)
        try:
            return cls(stream, timeout=timeout, retries=retries,
                       timeout_exceptions=(TimeoutError, serial.SerialTimeoutException))
        except Exception:
            stream.close()
            raise

    def request(self, opcode: int, payload: bytes = b"") -> bytes:
        if not isinstance(opcode, int) or not 0 <= opcode < 0x7F:
            raise ValueError("request opcode must be in 0x00..0x7e")
        with self._lock:
            frame = Frame(opcode, self._sequence, payload)
            self._sequence = (self._sequence + 1) & 0xFF
            encoded = frame.encode()
            previous_timeout = self.stream.timeout
            has_write_timeout = hasattr(self.stream, "write_timeout")
            previous_write_timeout = getattr(self.stream, "write_timeout", None)
            mismatch = None
            try:
                for attempt in range(self.retries + 1):
                    self._decoder.reset()
                    deadline = time.monotonic() + self.timeout
                    try:
                        offset = 0
                        while offset < len(encoded):
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                raise TransportTimeout("serial write timed out")
                            if has_write_timeout:
                                self.stream.write_timeout = remaining
                            written = self.stream.write(encoded[offset:])
                            if not isinstance(written, int) or not 0 <= written <= len(encoded) - offset:
                                raise ProtocolError("stream.write returned an invalid byte count")
                            offset += written
                            if written == 0:
                                time.sleep(min(0.001, remaining))
                        while True:
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                raise TransportTimeout("serial response timed out")
                            self.stream.timeout = remaining
                            # pyserial read(n) waits for n bytes or its timeout.
                            # Read queued bytes, or wait for just the first byte.
                            read_size = max(1, min(64, getattr(self.stream, "in_waiting", 1)))
                            chunk = self.stream.read(read_size)
                            if not isinstance(chunk, (bytes, bytearray, memoryview)) or len(chunk) > read_size:
                                raise ProtocolError("stream.read returned an invalid byte count/type")
                            if not chunk:
                                time.sleep(min(0.001, remaining))
                                continue
                            for response in self._decoder.feed(chunk):
                                if response == Frame(POLL, 0):
                                    if opcode == POLL:
                                        return b""
                                    continue
                                if response.sequence != frame.sequence:
                                    mismatch = response.sequence
                                    continue
                                if response.opcode == NACK:
                                    if len(response.payload) != 4:
                                        raise ProtocolError("NACK payload must contain errno i32")
                                    raise NackError(struct.unpack("<i", response.payload)[0],
                                                    opcode, frame.sequence)
                                if response.opcode != (opcode | 0x80):
                                    raise ProtocolError(f"unexpected response opcode 0x{response.opcode:02x}; "
                                                        f"expected 0x{opcode | 0x80:02x}")
                                return response.payload
                    except self._timeout_exceptions:
                        if attempt == self.retries:
                            if mismatch is not None:
                                raise SequenceMismatchError(
                                    f"wrong response sequence {mismatch}; expected {frame.sequence} "
                                    f"after {attempt + 1} attempts") from None
                            raise TransportTimeout(
                                f"timeout for opcode=0x{opcode:02x} sequence={frame.sequence} "
                                f"after {attempt + 1} attempts") from None
            finally:
                self._decoder.reset()
                self.stream.timeout = previous_timeout
                if has_write_timeout:
                    self.stream.write_timeout = previous_write_timeout
