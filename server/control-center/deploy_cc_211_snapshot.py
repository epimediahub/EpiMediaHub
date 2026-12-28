#!/usr/bin/env python3
"""Resume the pinned Control Center 2.1.1 deployment with a stable WAL backup."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import time

INSTALLER = Path("/root/deploy_control_center_upgrade.py")
INSTALLER_SHA = "710ca74978215d32c447e38272f003a386ee6433d3b4770528f1fae2aebb7be3"
RESERVE = 4 * 1024**3
MAX_SECONDS = 1200

def check_free(src, dst, reserve):
    for directory in {src.parent, dst.parent}:
        if shutil.disk_usage(directory).free < reserve:
            raise OSError("Backup abgebrochen: weniger als 4 GiB freier Speicher (WAL-Reserve).")

def snapshot_backup(src, dst, *, reserve=RESERVE):
    """Pin one read transaction so other SQLite writers cannot restart a copy."""
    if dst.exists() or dst.is_symlink():
        raise FileExistsError("Backup-Ziel existiert bereits.")
    check_free(src, dst, reserve)
    deadline = time.monotonic() + MAX_SECONDS
    last_log = 0.0
    previous_remaining = None
    def progress(status, remaining, total):
        nonlocal last_log, previous_remaining
        now = time.monotonic()
        if now > deadline:
            raise TimeoutError("Zeitlimit der Snapshot-Kopie erreicht.")
        check_free(src, dst, reserve)
        if previous_remaining is not None and remaining > previous_remaining and status in (0, 101):
            raise RuntimeError("Snapshot-Kopie wurde unerwartet neu gestartet.")
        if status in (0, 101):
            previous_remaining = remaining
        if now - last_log >= 10 or remaining == 0:
            percent = (100 * (total - remaining) / total) if total else 0
            print(f"Snapshot {src.name}: {percent:.1f} %", flush=True)
            last_log = now
    print(f"Starte konsistente Sicherung: {src.name}", flush=True)
    with contextlib.closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)) as a:
        a.execute("PRAGMA busy_timeout=10000")
        a.execute("PRAGMA query_only=ON")
        mode = a.execute("PRAGMA journal_mode").fetchone()[0].lower()
        if src.stat().st_size > 128 * 1024**2 and mode != "wal":
            raise RuntimeError("Grosse Live-Datenbank ohne WAL: keine lang laufende Lesesperre erzwingen.")
        a.execute("BEGIN")
        a.execute("SELECT count(*) FROM sqlite_master").fetchone()
        with contextlib.closing(sqlite3.connect(dst)) as b:
            try:
                a.backup(b, pages=2048, progress=progress, sleep=0.1)
            finally:
                a.rollback()
            print(f"Pruefe Sicherung: {src.name}", flush=True)
            check_deadline = time.monotonic() + MAX_SECONDS
            b.set_progress_handler(lambda: int(time.monotonic() > check_deadline), 20000)
            result = b.execute("PRAGMA quick_check(1)").fetchone()
            if result != ("ok",):
                raise RuntimeError("SQLite-Sicherung fehlerhaft: " + src.name)
    os.chmod(dst, 0o600)
    print("PASS: SQLite-Sicherung geprueft: " + src.name, flush=True)

def main():
    if os.geteuid() != 0:
        raise RuntimeError("Als root ausfuehren.")
    os.umask(0o077)
    if not INSTALLER.is_file() or INSTALLER.is_symlink():
        raise RuntimeError("Gepruefter Original-Installer fehlt.")
    if hashlib.sha256(INSTALLER.read_bytes()).hexdigest() != INSTALLER_SHA:
        raise RuntimeError("Original-Installer: falsche Pruefsumme.")
    spec = importlib.util.spec_from_file_location("pinned_upgrade", INSTALLER)
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    d.backup_db = snapshot_backup
    d.main_upgrade()

if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print("ABBRUCH:", type(exc).__name__, str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
