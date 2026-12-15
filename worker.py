"""Offline worker. Only the verified, local R283 runtime is imported."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def verify(files):
    """Resolve and authenticate every component before loading any model code."""
    from concurrent.futures import ThreadPoolExecutor
    from hashlib import file_digest
    from stat import S_ISLNK, FILE_ATTRIBUTE_REPARSE_POINT
    from functools import lru_cache
    import os

    @lru_cache(None)
    def regular_path(path):
        if path == ROOT:
            return
        regular_path(path.parent)
        info = os.lstat(path)
        if S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Unexpected link in ReelName path: " + str(path))

    def verify_one(pair):
        key, expected = pair
        if any(part in ("", ".", "..") for part in key.split("/")) or "\\" in key or ":" in key:
            raise ValueError("Unexpected ReelName path: " + key)
        path = ROOT / key
        if not path.is_relative_to(ROOT):
            raise ValueError("Unexpected ReelName path: " + key)
        regular_path(path)
        with path.open("rb", buffering=0) as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("ReelName component failed verification: " + key)

    # Parallelize disk reads, limit the number of live 256 KiB digest buffers.
    with ThreadPoolExecutor(6, "verify") as pool:
        for _ in pool.map(verify_one, files.items()):
            pass


def load():
    release = json.loads((ROOT / "model/release.json").read_bytes())
    if (release["training_version"], release["release_version"]) != ("R283", "1.3.2"):
        raise ValueError("Expected ReelName 1.3.2 (R283)")
    manifest = json.loads((ROOT / "model/manifest.json").read_bytes())
    verify(manifest["files"])
    # This standalone interpreter serves more patterns than the CPython 3.12 default.
    import re
    if hasattr(re, "_MAXCACHE"):
        re._MAXCACHE = max(re._MAXCACHE, 4096)
    if hasattr(re, "_MAXCACHE2"):
        re._MAXCACHE2 = max(re._MAXCACHE2, 2048)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    from title_lookup import ENABLED
    if not ENABLED:
        from stage153.runtime import Parser
        return Parser("R169", device="cpu")
    from stage283.runtime import Parser
    return Parser(device="cpu")


def reply(value):
    sys.stdout.buffer.write(json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n")
    sys.stdout.buffer.flush()


def parse(parser, req):
    inputs = req["items"]
    if not isinstance(inputs, list) or len(inputs) > 128:
        raise ValueError("Expected up to 128 items")
    batch = []
    for row in inputs:
        name, parent = row["filename"], row.get("parent")
        if not isinstance(name, str) or (parent is not None and not isinstance(parent, str)):
            raise ValueError("Expected filename and optional parent")
        batch.append((name, parent))
    results = parser.many(batch)
    if len(results) != len(batch):
        raise ValueError("Incorrect result count")
    return {"results": results}


if __name__ == "__main__":
    engine = load()
    reply({"ready": True})
    for line in sys.stdin.buffer:
        try:
            reply(parse(engine, json.loads(line.decode("utf-8-sig"))))
        except Exception as err:
            reply({"error": str(err)})
