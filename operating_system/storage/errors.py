"""Stable negative error codes shared by MicroFS and its block backend."""

EINVAL = -22
ENOENT = -2
EEXIST = -17
ENOSPC = -28
EIO = -5


class FSError(OSError):
    """Storage failure; ``code`` is a negative errno, ``errno`` is positive."""

    def __init__(self, code: int, message: str):
        self.code = code
        super().__init__(-code, message)
