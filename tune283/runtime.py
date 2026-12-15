"""Post-process title only. No request strings or prediction caches are retained."""
from functools import lru_cache
from .packed import Buckets
from .filter import EXT, SCRIPT, LATIN, HAN, key, shape, proposal
from .spans import DIRECTORY, blake2b, bisect_left
from pathlib import Path
import json


class Reader:
    """Read the short matching bucket only. Bound the resident data for long runs."""
    def __init__(self, path):
        self.reader = Buckets(path, 8, 1 << 21)
        self.present = memoryview(self.reader.header)[DIRECTORY:]
        self.bucket = lru_cache(512)(self.reader.read)

    def lookup(self, kind, title):
        digest = blake2b(kind + title.encode(), digest_size=8).digest()
        token = int.from_bytes(digest, "big")
        if not self.present[token >> 43] & (1 << (digest[2] & 7)):
            return ()
        values = memoryview(self.bucket(token >> 48)).cast("Q")
        code = (token << 16) & 0xffffffffffffffff
        i = bisect_left(values, code)
        if i == len(values) or values[i] >> 16 != code >> 16:
            return ()
        hits = [values[i] & 65535]
        i += 1
        while i < len(values) and values[i] >> 16 == code >> 16:
            hits.append(values[i] & 65535)
            i += 1
        return tuple(hits)


class Refiner:
    def __init__(self, folder=None):
        if folder is None:
            folder = Path(__file__).resolve().parents[1] / "runs/r283-boundary"
        policy = json.loads((folder/"policy.json").read_bytes())
        self.weights = policy["weights"]
        self.rules = [(frozenset(k for k in keys if not k.startswith("!")),
                       frozenset(k[1:] for k in keys if k.startswith("!")))
                      for keys, support in policy["rules"]]
        self.lookup = Reader(folder/"titles.bin").lookup

    def title(self, f, p, old, season, episodes):
        if p or len(f) > 260 or not (ext := EXT.search(f)):
            return old
        stem = f[:ext.start()]
        if not LATIN.search(stem) or SCRIPT.search(stem):
            return old
        if HAN.search(stem) and not (old and HAN.search(old) and LATIN.search(old)):
            return old
        if old and key(old) not in key(stem):
            return old
        z = proposal(f, p, old, season, episodes, self.lookup, self.weights)
        if z:
            attrs = shape(f, old, season, episodes) | z[1]
            if any(yes <= attrs and no.isdisjoint(attrs) for yes, no in self.rules):
                return z[0]
        return old

    def refine(self, f, p, b):
        old = b.get("title")
        new = self.title(f, p, old, b.get("season"), bool(b.get("episodes")))
        return b if new == old else dict(b, title=new)
