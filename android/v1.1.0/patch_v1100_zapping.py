#!/usr/bin/env python3
"""Apply the reviewed 1.0.98 -> 1.1.0 integration to a clean reconstructed tree."""
import os
from pathlib import Path
import subprocess

java = Path(os.environ["PROJECT_ROOT"]) / "app/src/main/java/de/epimediahub/app"
patch = Path(__file__).resolve().with_name("integration.patch")
args = ["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", str(patch)]
subprocess.run(args + ["--dry-run"], cwd=java, check=True)
subprocess.run(args, cwd=java, check=True)
