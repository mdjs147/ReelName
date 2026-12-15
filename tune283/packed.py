"""Bound the space used by old title indexes without dropping any key bits."""
from functools import lru_cache
import struct
import zlib
import mmap
from threading import local


class _Handle:
    def __init__(self, path):
        self.fp = path.open("rb", buffering=0)

    def __del__(self):
        if hasattr(self, "fp"):
            self.fp.close()


class Buckets:
    """Memory-map only the directory. Use bounded reads for the payload."""
    def __init__(self, path, width, extra=0):
        self.path = path
        self.width = width
        self.base = 262148 + extra
        with path.open("rb") as fp:
            self.header = mmap.mmap(fp.fileno(), self.base, access=mmap.ACCESS_READ)
        self.offsets = memoryview(self.header)[:262148].cast("I")
        self.files = local()
        if self.base + width * self.offsets[-1] != path.stat().st_size:
            raise ValueError("Bad title directory")

    def read(self, index):
        if not hasattr(self.files, "handle"):
            self.files.handle = _Handle(self.path)
        fp = self.files.handle.fp
        start = self.offsets[index]
        length = (self.offsets[index+1] - start) * self.width
        fp.seek(self.base + start * self.width)
        data = fp.read(length)
        if len(data) != length:
            raise OSError("Incomplete ReelName title evidence")
        return data


class Blocks:
    def __init__(self, raw, base):
        n, = struct.unpack_from("<I", raw, base)
        self.data = base + 4 + n * 4
        self.offsets = memoryview(raw)[base+4:self.data].cast("I")
        self.raw = raw
        if self.data + self.offsets[-1] != len(raw):
            raise ValueError("Bad title block directory")

    @lru_cache(8)
    def read(self, index):
        start = self.data + self.offsets[index]
        end = self.data + self.offsets[index+1]
        return zlib.decompress(self.raw[start:end])

    def line(self, offset):
        index, skip = divmod(offset, 16384)
        part = self.read(index)
        end = part.find(b"\n", skip)
        if end >= 0:
            return part[skip:end]
        parts = [part[skip:]]
        while index + 2 < len(self.offsets):
            index += 1
            part = self.read(index)
            end = part.find(b"\n")
            if end >= 0:
                return b"".join(parts + [part[:end]])
            parts.append(part)
        raise ValueError("Missing value terminator")


class Prior:
    def __init__(self, path):
        self.reader = Buckets(path, 6)

    @lru_cache(2048)
    def __contains__(self, value):
        data = self.reader.read(value >> 48)
        target = value.to_bytes(8, "big")[2:]
        pos = data.find(target)
        while pos >= 0:
            if pos % 6 == 0:
                return True
            pos = data.find(target, pos + 1)
        return False
