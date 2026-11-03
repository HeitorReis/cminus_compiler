"""Storage integration tests; run with python -m unittest operating_system.tests.test_storage."""

import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from operating_system.storage import (
    BLOCK_SIZE, EEXIST, EINVAL, EIO, ENOENT, ENOSPC, FSError,
    FileBlockDevice, MicroFS,
)


class FailingDisk(FileBlockDevice):
    """Write part of the temporary image, then simulate host I/O failure."""

    fail = False

    def _write_image(self, stream, image):
        if self.fail:
            stream.write(image[:97])
            raise OSError("injected partial write")
        super()._write_image(stream, image)


class MemoryDisk:
    """Minimal alternate backend; no filesystem paths or inheritance needed."""

    def __init__(self):
        self.image = b""
        self.flushed = False

    def read_image(self):
        return self.image

    def replace_image(self, image):
        self.image = image

    def flush(self):
        self.flushed = True


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "disk.img"
        self.fs = MicroFS(self.path, block_count=16, max_files=4)

    def assert_error(self, code, callable_, *args):
        with self.assertRaises(FSError) as caught:
            callable_(*args)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(caught.exception.errno, -code)

    def rewrite(self, mutate, *, checksum=True):
        image = bytearray(self.path.read_bytes())
        mutate(image)
        if checksum:
            image[32:64] = hashlib.sha256(image[:32] + image[64:]).digest()
        self.path.write_bytes(image)

    def test_constructor_and_missing_volume_never_format_implicitly(self):
        self.assertFalse(self.path.exists())
        self.assert_error(EIO, self.fs.mount)
        self.assert_error(EIO, self.fs.list_files)
        self.assertFalse(self.path.exists())
        result = self.fs.fsck()
        self.assertFalse(result.ok)
        self.assertEqual(result.code, EIO)
        self.assertTrue(result.errors)

    def test_multiblock_binary_and_empty_files_persist_across_reset(self):
        self.fs.format()
        data = bytes(range(256)) + b"\x00tail\xff" * 3
        self.fs.write_file("z-data", data)
        self.fs.write_file("empty", b"")
        self.fs.write_file("exact", bytes(range(64)))
        self.fs.flush()
        reset = MicroFS(self.path).mount()
        self.assertEqual(reset.block_count, 16)
        self.assertEqual(reset.max_files, 4)
        self.assertEqual(reset.list_files(), ["empty", "exact", "z-data"])
        self.assertEqual(reset.read_file("z-data"), data)
        self.assertEqual(reset.read_file("exact"), bytes(range(64)))
        self.assertEqual(reset.read_file("empty"), b"")
        result = reset.fsck()
        self.assertTrue(result.ok)
        self.assertEqual(result.file_count, 3)
        self.assertEqual(result.used_blocks, 11)
        self.assertEqual(result.free_blocks, 5)
        self.assertEqual(result.generation, 4)

    def test_new_python_process_reads_committed_image(self):
        self.fs.format().write_file("saved", b"persisted\x00\xff")
        code = (
            "import sys; from operating_system.storage import MicroFS; "
            "assert MicroFS(sys.argv[1]).mount().read_file('saved') == "
            "b'persisted\\x00\\xff'"
        )
        result = subprocess.run(
            [sys.executable, "-c", code, str(self.path)],
            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_overwrite_rename_remove_and_format(self):
        self.fs.format()
        self.fs.write_file("a", b"a" * 130)
        self.fs.write_file("a", b"short")
        self.assertEqual(self.fs.read_file("a"), b"short")
        self.assertEqual(self.fs.fsck().free_blocks, 10)
        self.fs.rename("a", "b")
        self.fs.rename("b", "b")
        self.assertEqual(MicroFS(self.path).mount().list_files(), ["b"])
        self.fs.remove("b")
        self.assertEqual(MicroFS(self.path).mount().list_files(), [])
        self.fs.create_file("again", b"data")
        self.fs.format()
        self.assertEqual(self.fs.list_files(), [])
        self.assertEqual(self.path.stat().st_size, 16 * BLOCK_SIZE)

    def test_duplicate_and_missing_names(self):
        self.fs.format()
        self.fs.create_file("a", b"first")
        self.fs.create_file("b")
        before = self.path.read_bytes()
        self.assert_error(EEXIST, self.fs.create_file, "a", b"second")
        self.assert_error(EEXIST, self.fs.rename, "a", "b")
        for method in (self.fs.read_file, self.fs.remove):
            self.assert_error(ENOENT, method, "missing")
        self.assert_error(ENOENT, self.fs.rename, "missing", "new")
        self.assert_error(ENOENT, self.fs.rename, "missing", "missing")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.fs.read_file("a"), b"first")

    def test_name_and_data_validation(self):
        self.fs.format()
        invalid = ["", ".", "..", "a/b", "a\\b", "x\x00y", "a\n", "a\x7f", "\u00e9", "a" * 32, None, 42]
        for name in invalid:
            with self.subTest(name=name):
                self.assert_error(EINVAL, self.fs.write_file, name, b"")
                self.assert_error(EINVAL, self.fs.read_file, name)
                self.assert_error(EINVAL, self.fs.rename, "source", name)
                self.assert_error(EINVAL, self.fs.remove, name)
        for data in ("text", bytearray(b"data"), None, 5):
            self.assert_error(EINVAL, self.fs.write_file, "valid", data)
        self.fs.write_file("a" * 31, b"ok")
        self.assertEqual(self.fs.read_file("a" * 31), b"ok")

    def test_geometry_validation(self):
        for block_count, max_files in [(2, 1), (0, 1), (16, 0), (65537, 4), (2000, 1025), (16.0, 4), (True, 1)]:
            with self.subTest(block_count=block_count, max_files=max_files):
                with self.assertRaises(FSError) as caught:
                    MicroFS(self.path, block_count=block_count, max_files=max_files)
                self.assertEqual(caught.exception.code, EINVAL)
        self.assert_error(EINVAL, FileBlockDevice, "")

    def test_full_volume_failed_growth_preserves_data_and_reuses_space(self):
        fs = MicroFS(self.path, block_count=8, max_files=2).format()
        full = b"x" * (5 * BLOCK_SIZE)
        fs.write_file("full", full)
        self.assertEqual(fs.fsck().free_blocks, 0)
        fs.create_file("empty")
        before = self.path.read_bytes()
        self.assert_error(ENOSPC, fs.write_file, "full", full + b"x")
        self.assert_error(ENOSPC, fs.write_file, "empty", b"y")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(fs.read_file("full"), full)
        fs.write_file("full", b"z" * (4 * BLOCK_SIZE))
        fs.write_file("empty", b"y" * BLOCK_SIZE)
        self.assertEqual(fs.fsck().free_blocks, 0)
        fs.remove("full")
        fs.write_file("new", b"n" * (4 * BLOCK_SIZE))
        self.assertTrue(MicroFS(self.path).mount().fsck().ok)

    def test_directory_full_independent_of_data_capacity(self):
        fs = MicroFS(self.path, block_count=8, max_files=2).format()
        fs.create_file("a")
        fs.create_file("b")
        before = self.path.read_bytes()
        self.assert_error(ENOSPC, fs.create_file, "c")
        self.assertEqual(self.path.read_bytes(), before)
        fs.write_file("a", b"still fits")
        fs.rename("a", "c")
        self.assertEqual(fs.list_files(), ["b", "c"])

    def test_alternate_backend(self):
        disk = MemoryDisk()
        fs = MicroFS(None, block_count=8, max_files=2, backend=disk).format()
        fs.write_file("bytes", b"abc" * 30)
        fs.flush()
        self.assertTrue(disk.flushed)
        reopened = MicroFS(None, backend=disk).mount()
        self.assertEqual(reopened.read_file("bytes"), b"abc" * 30)
        with self.assertRaises(FSError) as caught:
            MicroFS(None, backend=object())
        self.assertEqual(caught.exception.code, EINVAL)

    def test_byte_word_block_addressing(self):
        disk = FileBlockDevice(self.path)
        disk.replace_image(bytes(3 * BLOCK_SIZE))
        words = (0x01020304, 0xFFFFFFFF) + tuple(range(14))
        disk.write_words(1, words)
        self.assertEqual(disk.read_words(1), words)
        self.assertEqual(disk.read_block(1)[:8], b"\x04\x03\x02\x01\xff\xff\xff\xff")
        self.assertEqual(disk.read_block(0), bytes(BLOCK_SIZE))
        self.assertEqual(disk.read_block(2), bytes(BLOCK_SIZE))
        self.assertEqual(disk.block_count, 3)
        for index in (-1, 3, True, 0.5):
            self.assert_error(EINVAL, disk.read_block, index)
            self.assert_error(EINVAL, disk.write_block, index, bytes(64))
        self.assert_error(EINVAL, disk.write_block, 0, bytes(63))
        self.assert_error(EINVAL, disk.write_words, 0, [0] * 15)
        self.assert_error(EINVAL, disk.write_words, 0, [-1] * 16)
        self.assert_error(EINVAL, disk.write_words, 0, [2**32] * 16)
        self.assert_error(EINVAL, disk.write_words, 0, None)
        self.assert_error(EINVAL, disk.replace_image, bytes(65))

    def test_corrupt_data_detected_while_mounted_and_on_remount(self):
        self.fs.format().write_file("data", b"hello" * 20)
        before = self.path.read_bytes()
        self.rewrite(lambda image: image.__setitem__(5 * BLOCK_SIZE, 0xFF), checksum=False)
        corrupted = self.path.read_bytes()
        self.assert_error(EIO, self.fs.read_file, "data")
        self.assertFalse(self.fs.mounted)
        self.assert_error(EIO, self.fs.mount)
        result = self.fs.fsck()
        self.assertFalse(result.ok)
        self.assertIn("checksum", result.errors[0])
        self.assertEqual(self.path.read_bytes(), corrupted)
        self.assertNotEqual(corrupted, before)
        self.fs.format()
        self.assertTrue(self.fs.fsck().ok)

    def test_truncated_extended_and_unknown_images_rejected(self):
        self.fs.format()
        valid = self.path.read_bytes()
        candidates = [b"", valid[:32], valid[:-1], valid + bytes(64), b"wrong!!!" + valid[8:]]
        for image in candidates:
            with self.subTest(size=len(image)):
                self.path.write_bytes(image)
                self.assert_error(EIO, self.fs.mount)
                self.assertFalse(self.fs.mounted)
                self.assertFalse(self.fs.fsck().ok)
                self.assertEqual(self.path.read_bytes(), image)

    def test_superblock_fields_are_integrity_protected(self):
        self.fs.format()
        self.rewrite(lambda image: struct.pack_into("<Q", image, 24, 99), checksum=False)
        self.assert_error(EIO, self.fs.mount)
        self.assertIn("checksum", self.fs.fsck().errors[0])

    def test_structural_corruption_rejected_even_with_valid_volume_checksum(self):
        cases = {
            "geometry": lambda image: struct.pack_into("<I", image, 20, 1025),
            "generation": lambda image: struct.pack_into("<Q", image, 24, 0),
            "duplicate": lambda image: image.__setitem__(slice(128, 160), image[64:96]),
            "extent": lambda image: struct.pack_into("<I", image, 104, 0xFFFFFFFF),
            "length": lambda image: struct.pack_into("<Q", image, 96, 2**63),
            "name padding": lambda image: image.__setitem__(66, 1),
            "empty slot gap": lambda image: image.__setitem__(slice(64, 128), bytes(64)),
            "data checksum": lambda image: image.__setitem__(5 * 64, 0xFF),
            "block padding": lambda image: image.__setitem__(5 * 64 + 3, 1),
            "free block": lambda image: image.__setitem__(-1, 1),
        }
        for label, mutate in cases.items():
            with self.subTest(label=label):
                self.fs.format()
                self.fs.write_file("a", b"abc")
                self.fs.write_file("b", b"def")
                self.rewrite(mutate)
                self.assert_error(EIO, self.fs.mount)
                self.assertFalse(self.fs.fsck().ok)

    def test_stale_mount_requires_explicit_remount(self):
        self.fs.format()
        other = MicroFS(self.path).mount()
        other.write_file("external", b"new")
        self.assert_error(EIO, self.fs.write_file, "local", b"old")
        self.assertFalse(self.fs.mounted)
        self.assertEqual(self.fs.mount().list_files(), ["external"])

    def test_partial_write_failure_is_atomic_for_every_mutation(self):
        disk = FailingDisk(self.path)
        fs = MicroFS(self.path, block_count=16, max_files=4, backend=disk).format()
        fs.write_file("a", b"old" * 40)
        operations = [
            lambda: fs.write_file("a", b"replacement" * 20),
            lambda: fs.create_file("new", b"data"),
            lambda: fs.rename("a", "renamed"),
            lambda: fs.remove("a"),
            fs.format,
        ]
        original = self.path.read_bytes()
        for operation in operations:
            with self.subTest(operation=operation):
                disk.fail = True
                self.assert_error(EIO, operation)
                self.assertFalse(fs.mounted)
                self.assertEqual(self.path.read_bytes(), original)
                self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
                self.assertEqual(fs.mount().read_file("a"), b"old" * 40)
                self.assertTrue(fs.fsck().ok)
        disk.fail = False
        fs.write_file("a", b"successful retry")
        self.assertEqual(MicroFS(self.path).mount().read_file("a"), b"successful retry")

    def test_fsync_and_replace_failures_preserve_previous_snapshot(self):
        self.fs.format().write_file("a", b"old")
        original = self.path.read_bytes()
        for method in ("fsync", "replace"):
            with self.subTest(method=method):
                with patch(f"operating_system.storage.disk.os.{method}", side_effect=OSError("injected")):
                    self.assert_error(EIO, self.fs.write_file, "a", b"new")
                self.assertEqual(self.path.read_bytes(), original)
                self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
                self.assertEqual(self.fs.mount().read_file("a"), b"old")

    def test_temporary_stream_open_failure_closes_descriptor_and_cleans_up(self):
        self.fs.format().write_file("a", b"old")
        original = self.path.read_bytes()
        with patch("operating_system.storage.disk.os.fdopen", side_effect=OSError("injected open")):
            self.assert_error(EIO, self.fs.write_file, "a", b"new")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
        self.assertEqual(self.fs.mount().read_file("a"), b"old")

    def test_short_write_without_exception_is_not_published(self):
        class ShortWriter:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.stream.close()

            def write(self, data):
                return self.stream.write(data[:-1])

        self.fs.format().write_file("a", b"old")
        original = self.path.read_bytes()
        real_fdopen = os.fdopen
        with patch(
            "operating_system.storage.disk.os.fdopen",
            side_effect=lambda *args: ShortWriter(real_fdopen(*args)),
        ):
            self.assert_error(EIO, self.fs.write_file, "a", b"new")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
        self.assertEqual(self.fs.mount().read_file("a"), b"old")

    def test_failure_after_publication_requires_mount_to_resolve_commit(self):
        class AmbiguousDisk(MemoryDisk):
            fail = False

            def replace_image(self, image):
                super().replace_image(image)
                if self.fail:
                    raise OSError("failure after publication")

        disk = AmbiguousDisk()
        fs = MicroFS(None, block_count=8, max_files=2, backend=disk).format()
        fs.write_file("a", b"old")
        disk.fail = True
        self.assert_error(EIO, fs.write_file, "a", b"new")
        self.assert_error(EIO, fs.read_file, "a")
        self.assertEqual(fs.mount().read_file("a"), b"new")
        self.assertTrue(fs.fsck().ok)

    def test_abandoned_temporary_image_is_never_used_for_recovery(self):
        self.fs.format().write_file("a", b"published")
        abandoned = self.path.parent / ".disk.img.abandoned.tmp"
        abandoned.write_bytes(b"incomplete newer image")
        self.assertEqual(MicroFS(self.path).mount().read_file("a"), b"published")
        self.path.write_bytes(b"corrupt committed image")
        self.assert_error(EIO, MicroFS(self.path).mount)

    def test_flush_failure_requires_remount(self):
        self.fs.format()
        with patch.object(self.fs.backend, "flush", side_effect=OSError("injected flush")):
            self.assert_error(EIO, self.fs.flush)
        self.assertFalse(self.fs.mounted)
        self.assertTrue(self.fs.mount().fsck().ok)


if __name__ == "__main__":
    unittest.main()
