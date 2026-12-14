"""Offline R169 title lookups. Tables contain fingerprints and formatting edits."""
import hashlib
import json
import os
import struct

ENABLED = os.environ.get("REELNAME_TITLE_INDEXES", "1") != "0"
ROW = struct.Struct("<16sI")


def fingerprint(key):
    return hashlib.blake2b(key.encode("utf8"), digest_size=16).digest()


class Aliases:
    def __init__(self, payload):
        self.keys = frozenset(k for k, in struct.iter_unpack("16s", payload)) if ENABLED else frozenset()

    def __contains__(self, key):
        return fingerprint(key) in self.keys


def format_title(key, recipe):
    text = key.partition("/")[2]
    capitals, edits, rank = recipe
    letters = [c.upper() if capitals >> i & 1 else c for i, c in enumerate(text)]
    # Offsets count normalized input characters. Apply from the end to keep them stable.
    for start, skip, code in reversed(edits):
        letters[start:start+skip] = [chr(code)]
    title = "".join(letters)
    return title if rank is None else [title, rank]


class Lookup:
    """Fixed-size keys point to shared variable-length year lists or display edits."""

    def __init__(self, payload, years=False):
        count, = struct.unpack_from("<I", payload)
        end = 4 + count * ROW.size
        self.offsets = {k: pos for k, pos in ROW.iter_unpack(memoryview(payload)[4:end])}
        self.data = payload[end:]
        self.years = years

    @classmethod
    def read(cls, path, years=False):
        return cls(path.read_bytes(), years) if ENABLED else {}

    def get(self, key, default=None):
        pos = self.offsets.get(fingerprint(key))
        if pos is None:
            return default
        value = json.loads(self.data[pos:self.data.index(b"\n", pos)])
        return value if self.years else format_title(key, value)
