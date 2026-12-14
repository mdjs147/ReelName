"""Offline worker. Only the verified, local R169 runtime is imported."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def load():
    release = json.loads((ROOT / "model/release.json").read_bytes())
    if (release["training_version"], release["release_version"]) != ("R169", "1.2.2"):
        raise ValueError("Expected ReelName 1.2.2 (R169)")
    manifest = json.loads((ROOT / "model/manifest.json").read_bytes())
    for key, expected in manifest["files"].items():
        path = (ROOT / key).resolve()
        if not path.is_relative_to(ROOT) or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("ReelName component failed verification: " + key)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    from stage153.runtime import Parser
    return Parser("R169", device="cpu")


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
