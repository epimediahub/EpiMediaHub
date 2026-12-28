#!/usr/bin/env python3
"""Stage changes for the already installed Control Center. Never modify production.

The source hashes are pinned to 036827e3b849543247dd02971242586a0c27d5c8.
Do not install or activate this QA candidate before the integration checks.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tempfile

HERE=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(base,relative):
    p=Path(relative)
    if p.is_absolute() or '..' in p.parts or p.parts[0] not in ('control_center','static'):
        raise ValueError("Invalid manifest path")
    target=base/p
    if any((base/Path(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)):
        raise ValueError("Unexpected symbolic link: "+relative)
    return target
def prepare(source,dest):
    if dest.exists() or dest==source or source in dest.parents:
        raise ValueError("Choose a new staging directory outside the live source.")
    if "install_control_center(app, db)" not in (source/"wsgi.py").read_text():
        raise ValueError("Control Center installation marker missing.")
    m=json.loads((HERE/"upgrade_manifest.json").read_text())
    for name,digest in m["base"].items():
        p=safe(source,name)
        if not p.is_file() or sha(p)!=digest:raise ValueError("Live source has changed: "+name)
    for name,digest in m["changes"].items():
        p=safe(source,name)
        if name not in m["base"] and p.exists():raise ValueError("Unexpected live file: "+name)
        pkg=safe(HERE.parent if name.startswith("control_center/") else HERE.parent/"control_center",name)
        if not pkg.is_file() or sha(pkg)!=digest:raise ValueError("Candidate hash mismatch: "+name)
        if pkg.suffix==".py":compile(pkg.read_text(),str(pkg),"exec")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="epi-cc-upgrade-",dir=dest.parent) as tmp:
        stage=Path(tmp)/"stage"
        stage.mkdir(mode=0o700)
        for name in sorted(m["changes"]):
            pkg=safe(HERE.parent if name.startswith("control_center/") else HERE.parent/"control_center",name)
            p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(pkg,p)
        (stage/"upgrade_manifest.json").write_text(json.dumps(m,indent=2)+"\n")
        stage.rename(dest)
    print(f"QA staging ready: {len(m['changes'])} files. Production unchanged.")
    return len(m["changes"])
if __name__=="__main__":
    if len(sys.argv)!=3:raise SystemExit("Usage: prepare_control_center_upgrade.py SOURCE NEW_STAGING")
    prepare(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
