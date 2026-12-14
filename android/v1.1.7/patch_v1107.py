#!/usr/bin/env python3
"""1.1.7: preserve the recovery patch and replace only the intro asset in CI."""
import os
from pathlib import Path
p=Path(os.environ["PROJECT_ROOT"])/"app/build.gradle.kts"
s=p.read_text()
for old,new in (("versionCode = 1106","versionCode = 1107"),('versionName = "1.1.6"','versionName = "1.1.7"')):
    if s.count(old)!=1: raise SystemExit("Unexpected version anchor: "+old)
    s=s.replace(old,new,1)
p.write_text(s)
