#!/usr/bin/env python3
"""Stage the approved 1.1.0 launch resource and isolated stream-policy sources.
Do not enable on a release build until UI/player integration and its tests exist.
Run after patch_v198.py, with the original PROJECT_ROOT.
"""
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
tests.mkdir(parents=True, exist_ok=True)
shutil.copy2(intro, resource)
for name in ("V1100StreamPolicy.kt", "V1100StreamHealth.kt", "V1100HealthStore.kt", "V1100StreamSession.kt", "V1100TunePriority.kt"):
    shutil.copy2(here / name, java / name)
shutil.copy2(here / "V1100SimpleUi.kt", java / "V1100SimpleUi.kt")
for name in ("V1100StreamPolicyTest.kt", "V1100StreamHealthTest.kt", "V1100StreamSessionTest.kt", "V1100TunePriorityTest.kt"):
    shutil.copy2(here / name, tests / name)
subprocess.run([sys.executable, str(here / "patch_v1100_zapping.py")], check=True)
# Version remains unchanged until the features are wired into the production UI/player.
print("Staged verified intro, stream policy and manual zap integration. NOT a complete 1.1 release.")
