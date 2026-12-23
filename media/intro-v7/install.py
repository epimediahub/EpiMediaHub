#!/usr/bin/env python3
"""Install the operator-approved V7 master without re-encoding."""
import hashlib
import pathlib
import sys
import shutil
import json
here=pathlib.Path(__file__).resolve().parent
manifest=json.loads((here/"manifest.json").read_text())
project=pathlib.Path(sys.argv[1])
source=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else here/manifest["asset"]
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
if not source.is_file():
    raise SystemExit("Approved V7 master missing; do not publish 2.0")
if source.stat().st_size != manifest["bytes"] or digest(source)!=manifest["sha256"]:
    raise SystemExit("V7 master mismatch; do not publish 2.0")
target=project/manifest["resource"]
if not target.is_file() or not (project/"settings.gradle.kts").is_file():
    raise SystemExit("Expected Android source project missing")
tmp=target.with_suffix(".mp4.v7.tmp")
shutil.copyfile(source,tmp)
if digest(tmp)!=manifest["sha256"]:
    tmp.unlink()
    raise SystemExit("V7 copy verification failed")
tmp.replace(target)
print("Approved V7 master installed byte-for-byte. Existing resource identifier preserved.")
