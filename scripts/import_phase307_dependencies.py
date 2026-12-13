"""Run from repository root with the original dependency ZIP as argument."""
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

def install(archive, destination):
    destination = Path(destination)
    with ZipFile(archive) as z:
        prefix = "btc_frozen_dependencies/"
        manifest = json.loads(z.read(prefix + "manifest.json"))
        if sum(n.endswith(".py") for n in manifest) != 35:
            raise ValueError("Expected 35 original modules")
        payload = {}
        for name, digest in manifest.items():
            if Path(name).name != name or name in (".", ".."):
                raise ValueError("Invalid archive path")
            data = z.read(prefix + name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Checksum mismatch: " + name)
            payload[name] = data
        payload["manifest.json"] = z.read(prefix + "manifest.json")
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in payload.items():
        target = destination / name
        if target.exists() and target.read_bytes() != data:
            raise ValueError("Refusing to overwrite modified source: " + name)
    for name, data in payload.items():
        (destination / name).write_bytes(data)
    return len(payload)

if __name__ == "__main__":
    print("Verified files:", install(sys.argv[1], "btc_notes/frozen_original"))
