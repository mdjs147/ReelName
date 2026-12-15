"""Build the portable runtime only from the pinned release package."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import json
import shutil

EXPECTED = "e0dffa29911ce63587338865b99f01590620aa6f6c39e30d71ee8d457fa09f33"
package = Path("ReelName.1.3.0.nupkg")
dest = Path("/opt/reelname")
if sha256(package.read_bytes()).hexdigest() != EXPECTED:
    raise ValueError("Unexpected source package")
with ZipFile(package) as z:
    for key in z.namelist():
        if not key.startswith("tools/win-x64/"):
            continue
        name = key.removeprefix("tools/win-x64/")
        if not (name.startswith(("lib/", "licenses/")) or name in ("worker.py", "model/release.json")):
            continue
        if name.startswith(("lib/numpy/", "lib/numpy.libs/", "lib/onnxruntime/")) or name.endswith(".dll"):
            continue
        target = dest / PurePosixPath(name)
        if not target.resolve().is_relative_to(dest):
            raise ValueError(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = z.read(key)
        if name == "lib/media_name_trainer/tagger.py":
            if data.count(b"MediaNameTrainer.Crf.dll") != 1:
                raise ValueError("CRF loader changed")
            data = data.replace(b"MediaNameTrainer.Crf.dll", b"libReelNameCrf.so")
        target.write_bytes(data)
shutil.copyfile("libReelNameCrf.so", dest / "lib/libReelNameCrf.so")
shutil.copyfile("cli.py", dest / "cli.py")
metadata = dest / "model/release.json"
info = json.loads(metadata.read_bytes())
info["inference"].update(platform="Linux x86_64", target="CPython 3.12")
info["package_sha256"] = EXPECTED
metadata.write_text(json.dumps(info, indent=2), encoding="utf-8")
files = {p.relative_to(dest).as_posix(): sha256(p.read_bytes()).hexdigest()
         for p in sorted(dest.rglob("*")) if p.is_file()}
(dest / "model/manifest.json").write_text(json.dumps(dict(files=files), sort_keys=True), encoding="utf-8")
