"""Small, independent root-only filesystem for opaque data files.

MicroFS(path, block_count=256, max_files=16, backend=None) performs no implicit
format or mount. format() explicitly replaces a volume; mount() validates an
existing one and adopts its stored geometry. Names contain 1..31 printable
ASCII bytes, excluding slash, backslash, '.' and '..'. list_files() returns
sorted names. write_file() creates or replaces; create_file() is exclusive.
There are no subdirectories, permissions, timestamps or executable loaders.

Image format, version 1 (all integers little-endian):
* Block 0: <8sIIIIQ32s: magic, version, block bytes, total blocks, directory
  slots, generation, SHA-256 of the first 32 header bytes plus all other blocks.
* One 64-byte block per root directory slot: <32sQII16s: NUL-padded name,
  byte length, starting block, block count, first 16 bytes of SHA-256(file data).
  Used entries are sorted and packed; unused slots are all zero.
* File extents are contiguous and packed in directory order. Empty files have
  zero start/count. Partial blocks and all remaining free blocks are zero.

The minimum device has one header, max_files directory blocks and one data
block. Limits are 65536 total blocks and 1024 root entries. Each operation
rebuilds/validates a complete image in memory: this is a small simulator, not a
large-disk implementation. Overwrite and deletion reuse capacity immediately.

Mutation durability/atomicity comes from backend.replace_image(), whose
contract also includes read_image() and flush(). The file backend publishes
complete snapshots atomically; see disk.py for actual-crash limitations.
After an I/O failure MicroFS requires an explicit mount to recover. It never
repairs, reformats, or accepts a bad checksum automatically. fsck() is read-only
and reports integrity errors even when unmounted. A validated but externally
changed image also requires remount. Multiple writers require external locking;
the stale-image check does not provide cross-process compare-and-swap.
"""

from dataclasses import dataclass
import hashlib
import hmac
import struct

from .disk import BLOCK_SIZE, MAX_BLOCKS, FileBlockDevice
from .errors import EEXIST, EINVAL, EIO, ENOENT, ENOSPC, FSError

MAX_NAME_BYTES = 31
MAX_DIRECTORY_ENTRIES = 1024
_MAGIC = b"MICROFS1"
_VERSION = 1
_HEADER = struct.Struct("<8sIIIIQ32s")
_ENTRY = struct.Struct("<32sQII16s")


def _name_bytes(name: str) -> bytes:
    if not isinstance(name, str):
        raise FSError(EINVAL, "file name must be a string")
    try:
        encoded = name.encode("ascii")
    except UnicodeEncodeError as exc:
        raise FSError(EINVAL, "file name must use printable ASCII") from exc
    if (
        not 1 <= len(encoded) <= MAX_NAME_BYTES
        or name in (".", "..")
        or any(byte < 32 or byte > 126 or byte in (47, 92) for byte in encoded)
    ):
        raise FSError(EINVAL, "invalid root file name (maximum 31 ASCII bytes)")
    return encoded


def _geometry(block_count: int, max_files: int, code=EINVAL):
    if (
        type(block_count) is not int
        or type(max_files) is not int
        or not 1 <= max_files <= MAX_DIRECTORY_ENTRIES
        or not max_files + 2 <= block_count <= MAX_BLOCKS
    ):
        raise FSError(code, "invalid volume geometry")


@dataclass(frozen=True)
class FSCKResult:
    """Integrity report; used_blocks includes the header and directory.

    Counts are zero if validation fails; errors contains diagnostic strings
    and code is EIO. A healthy report has code=0 and errors=().
    """

    ok: bool
    errors: tuple[str, ...] = ()
    code: int = 0
    file_count: int = 0
    used_blocks: int = 0
    free_blocks: int = 0
    generation: int | None = None


@dataclass
class _Volume:
    files: dict[str, bytes]
    block_count: int
    max_files: int
    generation: int
    used_blocks: int


def _encode(files, block_count, max_files, generation) -> bytes:
    if len(files) > max_files:
        raise FSError(ENOSPC, "root directory is full")
    if not 1 <= generation <= 0xFFFFFFFFFFFFFFFF:
        raise FSError(EIO, "volume generation exhausted")
    data_start = 1 + max_files
    required = sum((len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE for data in files.values())
    if required > block_count - data_start:
        raise FSError(ENOSPC, "volume has no room for file data")
    image = bytearray(block_count * BLOCK_SIZE)
    next_block = data_start
    for slot, (name, data) in enumerate(sorted(files.items())):
        count = (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE
        record = _ENTRY.pack(
            _name_bytes(name), len(data), next_block if count else 0, count,
            hashlib.sha256(data).digest()[:16],
        )
        offset = (1 + slot) * BLOCK_SIZE
        image[offset : offset + BLOCK_SIZE] = record
        offset = next_block * BLOCK_SIZE
        image[offset : offset + len(data)] = data
        next_block += count
    image[:BLOCK_SIZE] = _HEADER.pack(
        _MAGIC, _VERSION, BLOCK_SIZE, block_count, max_files, generation, bytes(32)
    )
    image[32:64] = hashlib.sha256(image[:32] + image[64:]).digest()
    return bytes(image)


def _decode(image: bytes) -> _Volume:
    if len(image) < BLOCK_SIZE:
        raise FSError(EIO, "truncated superblock")
    magic, version, block_size, block_count, max_files, generation, digest = _HEADER.unpack(
        image[:BLOCK_SIZE]
    )
    if magic != _MAGIC or version != _VERSION or block_size != BLOCK_SIZE:
        raise FSError(EIO, "unrecognized MicroFS superblock")
    _geometry(block_count, max_files, EIO)
    if not generation or len(image) != block_count * BLOCK_SIZE:
        raise FSError(EIO, "invalid generation or truncated/extended volume")
    if not hmac.compare_digest(digest, hashlib.sha256(image[:32] + image[64:]).digest()):
        raise FSError(EIO, "volume checksum mismatch")
    files = {}
    next_block = 1 + max_files
    saw_empty = False
    previous_name = ""
    for slot in range(max_files):
        offset = (slot + 1) * BLOCK_SIZE
        record = image[offset : offset + BLOCK_SIZE]
        if record == bytes(BLOCK_SIZE):
            saw_empty = True
            continue
        if saw_empty:
            raise FSError(EIO, "directory entry after unused slot")
        raw_name, length, start, count, file_digest = _ENTRY.unpack(record)
        try:
            name = raw_name.split(b"\0", 1)[0].decode("ascii")
            encoded = _name_bytes(name)
        except (UnicodeDecodeError, FSError) as exc:
            raise FSError(EIO, "invalid directory name") from exc
        if raw_name != encoded.ljust(32, b"\0"):
            raise FSError(EIO, "invalid name padding")
        if name <= previous_name:
            raise FSError(EIO, "duplicate or unsorted directory names")
        previous_name = name
        expected_count = (length + BLOCK_SIZE - 1) // BLOCK_SIZE
        if (
            count != expected_count
            or start != (next_block if count else 0)
            or next_block + count > block_count
        ):
            raise FSError(EIO, "invalid, overlapping, or out-of-range file extent")
        offset = next_block * BLOCK_SIZE
        data = image[offset : offset + length]
        if not hmac.compare_digest(file_digest, hashlib.sha256(data).digest()[:16]):
            raise FSError(EIO, "file checksum mismatch")
        if any(image[offset + length : offset + count * BLOCK_SIZE]):
            raise FSError(EIO, "nonzero file block padding")
        files[name] = data
        next_block += count
    if any(image[next_block * BLOCK_SIZE :]):
        raise FSError(EIO, "nonzero unallocated blocks")
    return _Volume(files, block_count, max_files, generation, next_block)


class MicroFS:
    """Explicitly formatted/mounted filesystem, with replaceable image backend."""

    def __init__(self, path, *, block_count=256, max_files=16, backend=None):
        _geometry(block_count, max_files)
        self.backend = FileBlockDevice(path) if backend is None else backend
        if any(
            not callable(getattr(self.backend, method, None))
            for method in ("read_image", "replace_image", "flush")
        ):
            raise FSError(EINVAL, "backend must support image read, replace and flush")
        self.block_count = block_count
        self.max_files = max_files
        self._mounted = False
        self._image = None

    @property
    def mounted(self) -> bool:
        return self._mounted

    def _io(self, method, *args):
        try:
            return getattr(self.backend, method)(*args)
        except OSError as exc:
            self._mounted = False
            if isinstance(exc, FSError):
                raise
            raise FSError(EIO, f"backend {method} failed: {exc}") from exc

    def _read_image(self) -> bytes:
        image = self._io("read_image")
        if not isinstance(image, bytes) or len(image) > MAX_BLOCKS * BLOCK_SIZE:
            self._mounted = False
            raise FSError(EIO, "backend returned an invalid image")
        return image

    def _mounted_volume(self) -> _Volume:
        if not self._mounted:
            raise FSError(EIO, "volume is not mounted; call format() or mount()")
        try:
            image = self._read_image()
            volume = _decode(image)
            if image != self._image:
                raise FSError(EIO, "volume changed externally; remount required")
            return volume
        except FSError:
            self._mounted = False
            raise

    def format(self):
        """Explicitly discard existing contents and mount a new empty volume."""
        self._mounted = False
        image = _encode({}, self.block_count, self.max_files, 1)
        self._io("replace_image", image)
        self._image = image
        self._mounted = True
        return self

    def mount(self):
        """Validate the complete volume; a failure always leaves it unmounted."""
        self._mounted = False
        image = self._read_image()
        volume = _decode(image)
        self.block_count = volume.block_count
        self.max_files = volume.max_files
        self._image = image
        self._mounted = True
        return self

    def _commit(self, volume: _Volume):
        image = _encode(
            volume.files, volume.block_count, volume.max_files, volume.generation + 1
        )
        self._io("replace_image", image)
        self._image = image

    def list_files(self) -> list[str]:
        return sorted(self._mounted_volume().files)

    def read_file(self, name: str) -> bytes:
        _name_bytes(name)
        files = self._mounted_volume().files
        if name not in files:
            raise FSError(ENOENT, f"file does not exist: {name}")
        return files[name]

    def write_file(self, name: str, data: bytes):
        """Create or completely replace an opaque byte file in one commit."""
        self._write(name, data, exclusive=False)

    def create_file(self, name: str, data: bytes = b""):
        """Create exclusively, reporting EEXIST for an existing name."""
        self._write(name, data, exclusive=True)

    def _write(self, name, data, exclusive):
        _name_bytes(name)
        if not isinstance(data, bytes):
            raise FSError(EINVAL, "file contents must be bytes")
        volume = self._mounted_volume()
        if exclusive and name in volume.files:
            raise FSError(EEXIST, f"file already exists: {name}")
        volume.files[name] = data
        self._commit(volume)

    def rename(self, old: str, new: str):
        _name_bytes(old)
        _name_bytes(new)
        volume = self._mounted_volume()
        if old not in volume.files:
            raise FSError(ENOENT, f"file does not exist: {old}")
        if old == new:
            return
        if new in volume.files:
            raise FSError(EEXIST, f"file already exists: {new}")
        volume.files[new] = volume.files.pop(old)
        self._commit(volume)

    def remove(self, name: str):
        _name_bytes(name)
        volume = self._mounted_volume()
        if name not in volume.files:
            raise FSError(ENOENT, f"file does not exist: {name}")
        del volume.files[name]
        self._commit(volume)

    def fsck(self) -> FSCKResult:
        """Inspect persisted bytes without repairing or implicitly mounting."""
        try:
            volume = _decode(self._read_image())
        except FSError as exc:
            self._mounted = False
            return FSCKResult(False, (exc.strerror,), exc.code)
        return FSCKResult(
            True, file_count=len(volume.files), used_blocks=volume.used_blocks,
            free_blocks=volume.block_count - volume.used_blocks,
            generation=volume.generation,
        )

    def flush(self):
        """Validate the mounted volume and flush its published image."""
        self._mounted_volume()
        self._io("flush")
