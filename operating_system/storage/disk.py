"""Persistent simulated block device using only the Python standard library.

A byte is 8 bits. A logical block is 64 bytes, or sixteen unsigned 32-bit
little-endian words. Word addresses never stand in for byte offsets.

The backend contract used by MicroFS is read_image(), replace_image(bytes),
and flush(). A replacement backend must implement those three methods and
document its commit guarantees. Raw block writes intentionally do not update
filesystem checksums; they are also useful for simulating damaged media.

FileBlockDevice writes a complete temporary image in the destination directory,
flushes and fsyncs it, then publishes it with os.replace. Before replacement,
write failures leave the original image intact. An interrupted process may
leave an unused temporary file; it is never mounted or promoted automatically.
After replacement, a directory-fsync failure may report EIO even though the new
image is visible. Mount again to determine the committed state. Real power-loss
durability depends on the host filesystem, atomic-rename support and hardware;
Python has no portable directory fsync on Windows. This is not a multi-writer
device: callers must serialize access, including across processes.
"""

import os
from pathlib import Path
import struct
import tempfile

from .errors import EINVAL, EIO, FSError

BLOCK_SIZE = 64
WORD_SIZE = 4
WORDS_PER_BLOCK = BLOCK_SIZE // WORD_SIZE
MAX_BLOCKS = 65536
MAX_IMAGE_BYTES = MAX_BLOCKS * BLOCK_SIZE
_WORDS = struct.Struct("<16I")


class FileBlockDevice:
    """An image file with atomic snapshot replacement and raw block access.

    Construction does not create, truncate, or format an image. Its block
    count is determined by the existing image, not by a constructor default.
    """

    block_size = BLOCK_SIZE
    word_size = WORD_SIZE
    words_per_block = WORDS_PER_BLOCK
    atomic_replace = True

    def __init__(self, path):
        try:
            if not os.fspath(path):
                raise ValueError("empty image path")
            self.path = Path(path)
        except (TypeError, ValueError) as exc:
            raise FSError(EINVAL, "invalid image path") from exc

    def read_image(self) -> bytes:
        try:
            with self.path.open("rb") as stream:
                image = stream.read(MAX_IMAGE_BYTES + 1)
            if len(image) > MAX_IMAGE_BYTES:
                raise FSError(EIO, "image exceeds the simulated device limit")
            return image
        except (OSError, ValueError) as exc:
            if isinstance(exc, FSError):
                raise
            raise FSError(EIO, f"cannot read image: {exc}") from exc

    @property
    def block_count(self) -> int:
        image = self.read_image()
        self._check_geometry(image)
        return len(image) // BLOCK_SIZE

    @staticmethod
    def _check_geometry(image: bytes):
        if not image or len(image) % BLOCK_SIZE:
            raise FSError(EIO, "image length is not a positive number of blocks")

    @staticmethod
    def _check_index(index: int, block_count: int):
        if type(index) is not int or not 0 <= index < block_count:
            raise FSError(EINVAL, "block index outside the device")

    def read_block(self, index: int) -> bytes:
        image = self.read_image()
        self._check_geometry(image)
        self._check_index(index, len(image) // BLOCK_SIZE)
        return image[index * BLOCK_SIZE : (index + 1) * BLOCK_SIZE]

    def write_block(self, index: int, data: bytes):
        if not isinstance(data, bytes) or len(data) != BLOCK_SIZE:
            raise FSError(EINVAL, "a block write requires exactly 64 bytes")
        image = self.read_image()
        self._check_geometry(image)
        self._check_index(index, len(image) // BLOCK_SIZE)
        offset = index * BLOCK_SIZE
        self.replace_image(image[:offset] + data + image[offset + BLOCK_SIZE :])

    def read_words(self, index: int) -> tuple[int, ...]:
        return _WORDS.unpack(self.read_block(index))

    def write_words(self, index: int, words):
        try:
            values = tuple(words)
        except TypeError as exc:
            raise FSError(EINVAL, "words must be an iterable of integers") from exc
        if len(values) != WORDS_PER_BLOCK or any(
            type(value) is not int or not 0 <= value <= 0xFFFFFFFF
            for value in values
        ):
            raise FSError(EINVAL, "a block requires sixteen unsigned 32-bit words")
        self.write_block(index, _WORDS.pack(*values))

    def _write_image(self, stream, image: bytes):
        """Single injection point for a simulated short or failing host write."""
        if stream.write(image) != len(image):
            raise FSError(EIO, "short image write")

    def replace_image(self, image: bytes):
        if (
            not isinstance(image, bytes)
            or not image
            or len(image) % BLOCK_SIZE
            or len(image) > MAX_IMAGE_BYTES
        ):
            raise FSError(EINVAL, "replacement must contain complete device blocks")
        temporary = None
        descriptor = None
        try:
            descriptor, temporary = tempfile.mkstemp(
                prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent
            )
            stream = os.fdopen(descriptor, "wb")
            descriptor = None
            with stream:
                self._write_image(stream, image)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            temporary = None
            if os.name == "posix":
                directory_descriptor = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_descriptor)
                finally:
                    os.close(directory_descriptor)
        except (OSError, ValueError) as exc:
            if isinstance(exc, FSError):
                raise
            raise FSError(EIO, f"cannot commit image: {exc}") from exc
        finally:
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

    def flush(self):
        """Fsync the currently published image; commits already fsync writes."""
        try:
            with self.path.open("r+b") as stream:
                os.fsync(stream.fileno())
        except (OSError, ValueError) as exc:
            raise FSError(EIO, f"cannot flush image: {exc}") from exc
