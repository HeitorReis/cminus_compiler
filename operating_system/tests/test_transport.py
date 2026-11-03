"""Run from the repository root: python -m unittest discover -s operating_system/tests -p test_transport.py"""

import binascii
from collections import deque
import random
import struct
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

from operating_system.transport import (
    Frame, FrameDecoder, MAX_FRAME, NackError, ProtocolError,
    SequenceMismatchError, SerialTransport, TransportTimeout, crc16,
)


class FakeStream:
    """Fragmenting duck stream; on_request emulates the bridge/FPGA pair."""

    def __init__(self, on_request=None, read_size=64, write_size=64):
        self.timeout = 9.0
        self.write_timeout = 8.0
        self.on_request = on_request
        self.read_size = read_size
        self.write_size = write_size
        self.incoming = deque()
        self.requests = []
        self.decoder = FrameDecoder()
        self.closed = False
        self.read_timeouts = []
        self.write_timeouts = []

    def queue(self, data):
        self.incoming.extend(data)

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, size):
        self.read_timeouts.append(self.timeout)
        count = min(size, self.read_size, len(self.incoming))
        return bytes(self.incoming.popleft() for _ in range(count))

    def write(self, data):
        self.write_timeouts.append(self.write_timeout)
        count = min(len(data), self.write_size)
        for frame in self.decoder.feed(data[:count]):
            self.requests.append(frame)
            if self.on_request:
                self.on_request(self, frame)
        return count

    def close(self):
        self.closed = True


class CodecTests(unittest.TestCase):
    def test_golden_crc_and_wire_bytes(self):
        self.assertEqual(crc16(b"123456789"), 0x29B1)
        self.assertEqual(crc16(b""), 0xFFFF)
        self.assertEqual(Frame(0, 0).encode(), bytes.fromhex("a55a0100000074f2"))
        self.assertEqual(FrameDecoder().feed(bytes.fromhex("a55a0100000074f2")), [Frame(0, 0)])
        for size in range(49):
            body = bytes((1, 5, 255, size)) + bytes(range(size))
            self.assertEqual(crc16(body), binascii.crc_hqx(body, 0xFFFF))
            self.assertEqual(Frame(5, 255, bytes(range(size))).encode(),
                             b"\xa5\x5a" + body + struct.pack("<H", binascii.crc_hqx(body, 0xFFFF)))

    def test_every_fragment_boundary(self):
        frame = Frame(0x84, 255, bytes(range(48)))
        encoded = frame.encode()
        for split in range(len(encoded) + 1):
            decoder = FrameDecoder()
            self.assertEqual(decoder.feed(encoded[:split]) + decoder.feed(encoded[split:]), [frame])
        decoder = FrameDecoder()
        result = []
        for value in encoded:
            result += decoder.feed(bytes((value,)))
            self.assertLessEqual(len(decoder._buffer), MAX_FRAME)
        self.assertEqual(result, [frame])

    def test_noise_malformed_oversize_resync(self):
        good = Frame(7, 12, b"event")
        bad_crc = bytearray(Frame(1, 2, b"bad").encode())
        bad_crc[-1] ^= 0x40
        noise = b"\x00\x5a\xa5\xa5\x00" * 10000
        malformed = b"\xa5\x5a\x02\x00\x00\x00" + b"\xa5\x5a\x01\x03\x04\x31"
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(noise + malformed + bad_crc + good.encode()), [good])
        self.assertLessEqual(len(decoder._buffer), MAX_FRAME)

    def test_truncation_crc_resync_and_gap_reset(self):
        good = Frame(0x81, 3, b"ok")
        decoder = FrameDecoder()
        truncated = Frame(1, 2, b"abcdef").encode()[:-3]
        self.assertEqual(decoder.feed(truncated + good.encode()), [good])
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(Frame(2, 4, bytes(48)).encode()[:7]), [])
        decoder.reset()
        self.assertEqual(decoder.feed(good.encode()), [good])
        self.assertEqual(decoder.feed(b""), [])

    def test_payload_contains_sync_and_complete_nested_frame(self):
        nested = Frame(1, 2).encode()
        outer = Frame(6, 9, nested + b"\xa5\x5a" + bytes(20))
        decoder = FrameDecoder()
        split = 6 + len(nested)
        self.assertEqual(decoder.feed(outer.encode()[:split]), [])
        self.assertEqual(decoder.feed(outer.encode()[split:]), [outer])

    def test_multiple_frames_and_random_fragmentation(self):
        expected = [Frame(i, 255 - i, bytes(range(i % 49))) for i in range(100)]
        wire = b"".join(frame.encode() for frame in expected)
        randomizer = random.Random(123)
        decoder = FrameDecoder()
        result = []
        while wire:
            size = randomizer.randint(1, 100)
            result.extend(decoder.feed(wire[:size]))
            wire = wire[size:]
            self.assertLessEqual(len(decoder._buffer), MAX_FRAME)
        self.assertEqual(result, expected)

    def test_frame_validates_and_copies_payload(self):
        payload = bytearray(b"abc")
        frame = Frame(1, 2, payload)
        payload[0] = 0
        self.assertEqual(frame.payload, b"abc")
        for args in ((-1, 0), (256, 0), (1, -1), (1, 256), (1, 2, bytes(49))):
            with self.assertRaises(ValueError):
                Frame(*args)
        with self.assertRaises(TypeError):
            Frame(1, 2, "text")
        with self.assertRaises(TypeError):
            FrameDecoder().feed("text")


class SerialTransportTests(unittest.TestCase):
    def test_fragmented_reads_partial_writes_and_empty_poll(self):
        def reply(stream, frame):
            stream.queue(Frame(0, 0).encode())
            stream.queue(Frame(frame.opcode | 0x80, frame.sequence, b"data").encode())
        stream = FakeStream(reply, read_size=1, write_size=2)
        transport = SerialTransport(stream, timeout=0.05)
        self.assertEqual(transport.request(7), b"data")
        self.assertEqual(stream.requests, [Frame(7, 0)])
        self.assertTrue(all(0 < timeout <= 0.05 for timeout in stream.read_timeouts))
        self.assertTrue(all(0 < timeout <= 0.05 for timeout in stream.write_timeouts))
        self.assertEqual((stream.timeout, stream.write_timeout), (9.0, 8.0))

    def test_explicit_empty_poll_sequence_zero(self):
        stream = FakeStream(lambda stream, frame: stream.queue(Frame(0, 0).encode()))
        self.assertEqual(SerialTransport(stream, initial_sequence=12).request(0), b"")

    def test_timeout_retries_keep_sequence_and_do_not_repeat_mutation(self):
        seen = {}
        mutations = []
        def reply(stream, frame):
            key = (frame.opcode, frame.sequence)
            if key not in seen:
                mutations.append(frame.payload)
                seen[key] = Frame(frame.opcode | 0x80, frame.sequence, b"done").encode()
                return  # Lost first response; FPGA retains the dedup result.
            stream.queue(seen[key])
        stream = FakeStream(reply)
        transport = SerialTransport(stream, timeout=0.004, retries=2)
        self.assertEqual(transport.request(5, b"write"), b"done")
        self.assertEqual(stream.requests, [Frame(5, 0, b"write")] * 2)
        self.assertEqual(mutations, [b"write"])

    def test_timeout_exhaustion_keeps_connection_open_and_advances_sequence(self):
        stream = FakeStream()
        transport = SerialTransport(stream, timeout=0.002, retries=2)
        with self.assertRaisesRegex(TransportTimeout, "after 3 attempts"):
            transport.request(2, b"\x01")
        self.assertEqual(stream.requests, [Frame(2, 0, b"\x01")] * 3)
        self.assertFalse(stream.closed)
        self.assertEqual((stream.timeout, stream.write_timeout), (9.0, 8.0))
        stream.on_request = lambda stream, frame: stream.queue(Frame(0x81, frame.sequence).encode())
        self.assertEqual(transport.request(1), b"")
        self.assertEqual(stream.requests[-1].sequence, 1)

    def test_truncated_response_expires_before_retry(self):
        def reply(stream, frame):
            response = Frame(0x81, frame.sequence, b"ok").encode()
            stream.queue(response[:5] if len(stream.requests) == 1 else response)
        stream = FakeStream(reply)
        self.assertEqual(SerialTransport(stream, timeout=0.003, retries=1).request(1), b"ok")
        self.assertEqual(len(stream.requests), 2)

    def test_nack_signed_errno_no_retry(self):
        stream = FakeStream(lambda stream, frame: stream.queue(
            Frame(0xFF, frame.sequence, struct.pack("<i", -22)).encode()))
        with self.assertRaises(NackError) as caught:
            SerialTransport(stream).request(2)
        self.assertEqual(caught.exception.errno, -22)
        self.assertEqual(caught.exception.sequence, 0)
        self.assertIn("NACK", str(caught.exception))
        self.assertEqual(len(stream.requests), 1)
        self.assertFalse(stream.closed)

    def test_wrong_sequence_is_bounded_and_reported(self):
        stream = FakeStream(lambda stream, frame: stream.queue(Frame(0x81, 77).encode()))
        with self.assertRaisesRegex(SequenceMismatchError, "77; expected 0"):
            SerialTransport(stream, timeout=0.002, retries=1).request(1)
        self.assertEqual(len(stream.requests), 2)

    def test_stale_reply_wrong_sequence_then_matching_response(self):
        def reply(stream, frame):
            stream.queue(Frame(0xFF, 99, struct.pack("<i", -22)).encode())
            stream.queue(Frame(0x81, frame.sequence, b"ok").encode())
        self.assertEqual(SerialTransport(FakeStream(reply)).request(1), b"ok")

    def test_bad_crc_noise_then_response(self):
        def reply(stream, frame):
            corrupt = bytearray(Frame(0x81, frame.sequence, b"bad").encode())
            corrupt[-2] ^= 1
            stream.queue(b"noise" + corrupt + Frame(0x81, frame.sequence, b"ok").encode())
        self.assertEqual(SerialTransport(FakeStream(reply, read_size=3)).request(1), b"ok")

    def test_malformed_nack_and_wrong_opcode_are_protocol_errors(self):
        for response in (Frame(0xFF, 0, b"bad"), Frame(0x82, 0)):
            stream = FakeStream(lambda stream, frame: stream.queue(response.encode()))
            with self.assertRaises(ProtocolError):
                SerialTransport(stream).request(1)
            self.assertEqual(len(stream.requests), 1)
            self.assertEqual((stream.timeout, stream.write_timeout), (9.0, 8.0))

    def test_sequence_wraps(self):
        stream = FakeStream(lambda stream, frame: stream.queue(Frame(0x81, frame.sequence).encode()))
        transport = SerialTransport(stream, initial_sequence=255)
        transport.request(1)
        transport.request(1)
        self.assertEqual([frame.sequence for frame in stream.requests], [255, 0])

    def test_stalled_write_and_raised_write_timeout_retry(self):
        stream = FakeStream(write_size=0)
        with self.assertRaises(TransportTimeout):
            SerialTransport(stream, timeout=0.002, retries=1).request(1)
        self.assertEqual(stream.requests, [])
        self.assertFalse(stream.closed)
        class WriteTimeoutStream(FakeStream):
            def write(self, data):
                if not hasattr(self, "failed"):
                    self.failed = True
                    raise TimeoutError("write expired")
                return super().write(data)
        stream = WriteTimeoutStream(lambda stream, frame: stream.queue(Frame(0x81, frame.sequence).encode()))
        self.assertEqual(SerialTransport(stream, retries=1).request(1), b"")

    def test_real_connect_optional_pyserial_write_timeout(self):
        class SerialTimeoutException(OSError):
            pass
        class Port(FakeStream):
            def write(self, data):
                if not hasattr(self, "failed"):
                    self.failed = True
                    raise SerialTimeoutException("serial write timed out")
                return super().write(data)
        stream = Port(lambda stream, frame: stream.queue(Frame(0x81, frame.sequence).encode()))
        opened = []
        def serial_port(port, **options):
            opened.append((port, options))
            return stream
        module = types.SimpleNamespace(Serial=serial_port, SerialTimeoutException=SerialTimeoutException)
        with patch.dict(sys.modules, {"serial": module}):
            transport = SerialTransport.connect("COM_FAKE", timeout=0.03, retries=1)
            self.assertEqual(transport.request(1), b"")
        self.assertEqual(opened, [("COM_FAKE", {"baudrate": 115200, "timeout": 0.03,
                                                "write_timeout": 0.03})])
        self.assertFalse(stream.closed)

    def test_no_wait_for_full_64_bytes_and_stream_without_in_waiting(self):
        class ExactReadStream(FakeStream):
            @property
            def in_waiting(self):
                raise AttributeError("optional property")
            def read(self, size):
                self.asserted_size = size
                if size > len(self.incoming):
                    raise TimeoutError("read waited for missing bytes")
                return super().read(size)
        stream = ExactReadStream(lambda stream, frame: stream.queue(Frame(0x81, frame.sequence).encode()))
        self.assertEqual(SerialTransport(stream, retries=0).request(1), b"")
        self.assertEqual(stream.asserted_size, 1)

    def test_service_threads_share_connection_without_interleaving(self):
        class SlowStream(FakeStream):
            def write(self, data):
                time.sleep(0.0001)
                return super().write(data)
        stream = SlowStream(lambda stream, frame: stream.queue(
            Frame(frame.opcode | 0x80, frame.sequence, frame.payload).encode()), write_size=1)
        transport = SerialTransport(stream, timeout=0.1, retries=0)
        results = []
        errors = []
        def service(opcode):
            try:
                results.append(transport.request(opcode, bytes((opcode,))))
            except Exception as error:
                errors.append(error)
        threads = [threading.Thread(target=service, args=(opcode,)) for opcode in (6, 7)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=1)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertCountEqual(results, [b"\x06", b"\x07"])
        self.assertEqual([frame.sequence for frame in stream.requests], [0, 1])

    def test_configuration_and_invalid_commands(self):
        for options in ({"timeout": 0}, {"timeout": float("inf")}, {"retries": -1},
                        {"retries": 256}, {"initial_sequence": 256}):
            with self.assertRaises(ValueError):
                SerialTransport(FakeStream(), **options)
        transport = SerialTransport(FakeStream())
        for opcode in (-1, 0x7F, 0x80, 256):
            with self.assertRaises(ValueError):
                transport.request(opcode)
        with self.assertRaises(ValueError):
            transport.request(1, bytes(49))
        self.assertEqual(transport.stream.requests, [])


if __name__ == "__main__":
    unittest.main()
