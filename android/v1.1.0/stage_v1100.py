#!/usr/bin/env python3
"""Stage and verify the Android 1.1.0 test candidate after patch_v198.py."""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
app = Path(os.environ["PROJECT_ROOT"]) / "app"
intro = here / "EpiMediaHub_Intro_Galaxy_CRT_V4.mp4"
expected = "1546bdb26c870122a98ee90e00ceafaaab0260d70f4b8380994d642c5e80b93f"
if not intro.is_file() or hashlib.sha256(intro.read_bytes()).hexdigest() != expected:
    raise SystemExit("Missing or altered approved Galaxy CRT V4 intro")
resource = app / "src/main/res/raw/epimedia_intro_v5.mp4"
if not resource.is_file():
    raise SystemExit("Existing intro resource missing")
java = app / "src/main/java/de/epimediahub/app/ui"
tests = app / "src/test/java/de/epimediahub/app/ui"
if not java.is_dir():
    raise SystemExit("Unexpected Android source layout")
gradle = app / "build.gradle.kts"
config = gradle.read_text()
for old, new in (("versionCode = 1098", "versionCode = 1100"),
                 ('versionName = "1.0.98"', 'versionName = "1.1.0"')):
    if config.count(old) != 1:
        raise SystemExit(f"Unexpected base version: {old}")
    config = config.replace(old, new)
subprocess.run([sys.executable, str(here / "patch_v1100_zapping.py")], check=True)
tests.mkdir(parents=True, exist_ok=True)
for path in sorted(here.glob("V1100*.kt")):
    target = tests if path.name.endswith("Test.kt") else java
    shutil.copy2(path, target / path.name)
shutil.copy2(intro, resource)
gradle.write_text(config)
print("Integrated Android 1.1.0, Galaxy CRT V4, device sync, senior mode and tune priority.")
