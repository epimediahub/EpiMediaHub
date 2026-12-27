"""Offline-safe SQLite backup, verification and read-only service monitoring.

No credentials or record contents are printed. Backup files contain private data:
store them outside the web root, restrict permissions and encrypt off-site copies.
Restore creates a new file only; it never replaces a live database.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time

REQUIRED = {"customers", "activations", "devices", "pairings"}

def readonly(path: Path):
    return sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True, timeout=5)

def verify(path: Path, *, thorough: bool = True) -> None:
    with contextlib.closing(readonly(path)) as con:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not REQUIRED <= names:
            raise ValueError("required provisioning schema missing")
        if thorough:
            if con.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("database integrity check failed")
            if con.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("foreign key check failed")
        else:
            for name in sorted(REQUIRED):
                con.execute(f"SELECT 1 FROM {name} LIMIT 1").fetchone()

def snapshot(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink() or source == destination:
        raise FileExistsError("destination must be a new file")
    parent = destination.parent
    if not parent.is_dir():
        raise FileNotFoundError("destination directory must already exist")
    if parent.stat().st_mode & 0o077:
        raise PermissionError("backup directory must not be accessible to group or others")
    fd, filename = tempfile.mkstemp(prefix=".provisioning-", suffix=".db", dir=parent)
    os.close(fd)
    temporary = Path(filename)
    try:
        # SQLite's backup API includes committed WAL data, unlike plain file copy.
        with contextlib.closing(readonly(source)) as src, contextlib.closing(sqlite3.connect(temporary)) as dst:
            deadline = time.monotonic() + 120
            def check(status, remaining, total):
                if time.monotonic() > deadline:
                    raise TimeoutError("backup deadline exceeded")
            src.backup(dst, pages=128, progress=check, sleep=0.1)
            dst.commit()
        verify(temporary)
        with temporary.open("rb") as f:
            os.fsync(f.fileno())
        # Atomic publish without replacing an existing backup.
        os.link(temporary, destination)
        dirfd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        temporary.unlink(missing_ok=True)

def monitor(database: Path, backup: Path | None, max_age_hours: int, min_free_mib: int) -> dict:
    checks = {"database": False, "disk": False}
    try:
        verify(database, thorough=False)
        checks["database"] = True
    except (OSError, sqlite3.Error, ValueError):
        pass
    try:
        checks["disk"] = shutil.disk_usage(database.parent).free >= min_free_mib * 1024**2
    except OSError:
        pass
    if backup is not None:
        checks["backup_fresh"] = False
        try:
            age = time.time() - backup.stat().st_mtime
            if 0 <= age <= max_age_hours * 3600:
                verify(backup, thorough=False)
                checks["backup_fresh"] = True
        except (OSError, sqlite3.Error, ValueError):
            pass
    return {"ok": all(checks.values()), "checks": checks}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("backup", "stage-restore"):
        p = sub.add_parser(name)
        p.add_argument("source", type=Path)
        p.add_argument("destination", type=Path)
    p = sub.add_parser("verify")
    p.add_argument("database", type=Path)
    p = sub.add_parser("monitor")
    p.add_argument("database", type=Path)
    p.add_argument("--backup", type=Path)
    p.add_argument("--max-age-hours", type=int, default=30)
    p.add_argument("--min-free-mib", type=int, default=512)
    args = parser.parse_args(argv)
    try:
        if args.action in {"backup", "stage-restore"}:
            if args.action == "stage-restore":
                verify(args.source)
            snapshot(args.source, args.destination)
        elif args.action == "verify":
            verify(args.database)
        else:
            if args.max_age_hours <= 0 or args.min_free_mib <= 0:
                parser.error("monitor thresholds must be positive")
            result = monitor(args.database, args.backup, args.max_age_hours, args.min_free_mib)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["ok"] else 1
        print(json.dumps({"ok": True, "action": args.action}))
        return 0
    except (OSError, sqlite3.Error, ValueError) as e:
        print(json.dumps({"ok": False, "error": type(e).__name__}))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
