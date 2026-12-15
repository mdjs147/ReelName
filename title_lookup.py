"""Read-only R283 indexes. Each table stores 65537 row offsets, fixed keys, then JSON values."""
import hashlib
import json
import mmap
import os
import struct
import sys
from functools import lru_cache

ENABLED = os.environ.get("REELNAME_TITLE_INDEXES", "1") != "0"
ROW = struct.Struct("<16sI")
HEADER = struct.Struct("<4sI")
MAGIC = b"RN01"
BASE = HEADER.size + 65537 * 4
MISSING = object()


def fingerprint(key):
    return hashlib.blake2b(key.encode("utf8"), digest_size=16).digest()


@lru_cache(None)
def mapped(path):
    with path.open("rb") as stream:
        return mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ)


def uint64s(path):
    if sys.byteorder != "little":
        raise ValueError("Little-endian host required")
    return memoryview(mapped(path)).cast("Q")


def find(raw, key, start, size, lo, hi):
    while lo < hi:
        mid = (lo + hi) // 2
        pos = start + mid * size
        other = raw[pos:pos+16]
        if other == key:
            return pos
        if other < key:
            lo = mid + 1
        else:
            hi = mid
    return -1


class Aliases:
    def __init__(self, path):
        self.keys = mapped(path) if ENABLED else b""

    def __contains__(self, key):
        return find(self.keys, fingerprint(key), 0, 16, 0, len(self.keys) // 16) >= 0


def format_title(key, recipe):
    text = key.partition("/")[2]
    capitals, edits, rank = recipe
    letters = [c.upper() if capitals >> i & 1 else c for i, c in enumerate(text)]
    for start, skip, code in reversed(edits):
        letters[start:start+skip] = [chr(code)]
    title = "".join(letters)
    return title if rank is None else [title, rank]


class Lookup:
    def __init__(self, raw, years=False):
        self.raw = raw
        self.years = years
        magic, count = HEADER.unpack_from(raw)
        self.base = BASE + count * ROW.size
        from tune283.packed import Blocks
        self.blocks = Blocks(raw, self.base) if magic == b"RN02" else None
        if magic not in (MAGIC, b"RN02") or self.base > len(raw):
            raise ValueError("Malformed R283 index")

    @classmethod
    def read(cls, path, years=False):
        return cls(mapped(path), years) if ENABLED else {}

    def _encoded(self, k):
        bucket = (k[0] << 8) + k[1]
        lo, hi = struct.unpack_from("<II", self.raw, HEADER.size + 4 * bucket)
        pos = find(self.raw, k, BASE, ROW.size, lo, hi)
        if pos < 0:
            return None
        off, = struct.unpack_from("<I", self.raw, pos + 16)
        if self.blocks is not None:
            return self.blocks.line(off)
        pos = self.base + off
        end = self.raw.find(b"\n", pos)
        if end < 0:
            raise ValueError("Missing value terminator")
        return self.raw[pos:end]

    def get(self, key, default=None):
        encoded = self._encoded(fingerprint(key))
        if encoded is None:
            return default
        value = json.loads(encoded)
        return value if self.years else format_title(key, value)

    def __getitem__(self, key):
        result = self.get(key, MISSING)
        if result is MISSING:
            raise KeyError(key)
        return result

    def __contains__(self, key):
        return self._encoded(fingerprint(key)) is not None
