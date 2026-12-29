#!/usr/bin/env python3
"""Apply a checksum-gated integration patch to the exact 2.1.0 QA source."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

here=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
manifest=json.loads((here/"manifest.json").read_text())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
for rel,meta in manifest.items():
    if sha(root/rel)!=meta["before"]:
        raise SystemExit("Unexpected source: "+rel)
build=root/"app/build.gradle.kts"
s=build.read_text()
assert s.count("versionCode = 2100")==1 and s.count('versionName = "2.1.0"')==1
with tempfile.TemporaryDirectory() as tmp:
    stage=Path(tmp)
    for rel,meta in manifest.items():
        dest=stage/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if meta["before"] is not None:dest.write_bytes((root/rel).read_bytes())
    subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",str(here/"app.patch")],cwd=stage,check=True)
    for rel,meta in manifest.items():
        if meta["before"] is None:
            (stage/rel).write_bytes((here/"payload"/rel).read_bytes())
        if sha(stage/rel)!=meta["after"]:raise SystemExit("Unexpected patched result: "+rel)
    for rel in manifest:
        dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((stage/rel).read_bytes())
build.write_text(s.replace("versionCode = 2100","versionCode = 2101").replace('versionName = "2.1.0"','versionName = "2.1.1"'))
print(f"Applied verified 2.1.1 integration overlay ({len(manifest)} source and asset files).")
