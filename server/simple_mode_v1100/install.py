#!/usr/bin/env python3
"""Add the 1.1 mode selector to an installed EpiMediaHub administrator dashboard."""
from __future__ import annotations

import argparse
from contextlib import closing
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path("/opt/epimediahub/provisioning")
DATABASE = Path("/var/lib/epimediahub/provisioning.db")
BACKUPS = Path("/var/backups/epimediahub")
SERVICE = "epimediahub-provisioning.service"
UPSTREAM = "https://raw.githubusercontent.com/epimediahub/EpiMediaHub/feature/v1100-simple-mode/server/simple_mode_v1100/"
HASHES = {'simple_mode_v1100.html': '4baac828bfee1f9f15f474767dcd07274710a37653406296ab7b86875b2fe962', 'simple_mode_v1100.py': 'fc2da3e1f330c28c9697c2ce4221d005e1f1c71d3f48fb0166d5b10183d25a3d'}
CARD = "templates/simple_mode_v1100.html"
HASHES["simple_mode_card.html"] = '5b5082dc5d0473871637c0c573aeb06f3d8571b4b16ad2f44bc29fad11239532'
HOOK = "from simple_mode_v1100 import install as install_simple_mode_v1100\ninstall_simple_mode_v1100(app, db)\n"
INCLUDE = '{% include "simple_mode_v1100.html" %}'
DASHBOARD = "templates/dashboard_v080.html"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def asset(name):
    local = Path(__file__).resolve().with_name(name)
    if local.is_file():
        value = local.read_bytes()
    else:
        with urllib.request.urlopen(UPSTREAM + name, timeout=30) as data:
            value = data.read(128 * 1024)
    require(hashlib.sha256(value).hexdigest() == HASHES[name], "Prüfsumme falsch: " + name)
    return value


def plan(root):
    for rel in ("wsgi.py", DASHBOARD, "app.py", "receiver_sync.py", "dashboard_security.py"):
        target = root / rel
        require(target.is_file() and target.resolve() == target, "Datei fehlt oder ist verlinkt: " + rel)
    wsgi = (root / "wsgi.py").read_text()
    template = (root / DASHBOARD).read_text()
    receiver = (root / "receiver_sync.py").read_text()
    require("install_dashboard_security(app)" in wsgi, "Dashboard-Schutz fehlt.")
    require("/v1/device/config" in receiver and "/v1/device/sync-result" in receiver,
            "Gerätesynchronisierung nicht erkannt.")
    if HOOK not in wsgi:
        require("simple_mode_v1100" not in wsgi, "Abweichende Erweiterung in wsgi.py.")
        wsgi = wsgi.rstrip() + "\n\n" + HOOK
    if INCLUDE not in template:
        anchor = 'data-open-dialog="rename-device-{{ device.id }}"'
        buttons = list(re.finditer(r"^[ \t]*<button\b[^>]*" + re.escape(anchor), template, re.M))
        require(len(buttons) == 1, "Gerätekarte nicht eindeutig. Keine Änderung.")
        pos = buttons[0].start()
        template = template[:pos] + "              " + INCLUDE + "\n" + template[pos:]
    require(template.count(INCLUDE) == 1 and wsgi.count(HOOK) == 1, "Mehrfache Integration.")
    files = {"simple_mode_v1100.py": asset("simple_mode_v1100.py"),
             CARD: asset("simple_mode_card.html"),
             DASHBOARD: template.encode(), "wsgi.py": wsgi.encode()}
    for rel, content in files.items():
        path = root / rel
        if rel == CARD and path.exists():
            require(path.resolve() == path and
                    hashlib.sha256(path.read_bytes()).hexdigest() in
                    (HASHES["simple_mode_v1100.html"], HASHES["simple_mode_card.html"]),
                    "Gerätekarte wurde individuell angepasst. Keine Änderung.")
        require(path.resolve() == path, "Ungültiges Ziel: " + rel)
        if rel.endswith(".py"):
            compile(content, rel, "exec")
    return {rel: content for rel, content in files.items()
            if not (root / rel).exists() or (root / rel).read_bytes() != content}


def validate_database(database):
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as con:
        con.execute("SELECT id,customer_id,device_id,platform,session_token_hash,config_version,enabled FROM devices LIMIT 0")
        con.execute("SELECT id,enabled FROM customers LIMIT 0")
        con.execute("SELECT actor_type,action,entity_type,entity_id,detail_json,created_at FROM audit_log LIMIT 0")


def write(path, content, metadata):
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".simple-mode-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            os.fchown(stream.fileno(), metadata.st_uid, metadata.st_gid)
            os.fchmod(stream.fileno(), stat.S_IMODE(metadata.st_mode))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def restart():
    subprocess.run(["systemctl", "restart", SERVICE], timeout=60, check=True)


def health(installed):
    for _ in range(25):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8787/health", timeout=3) as response:
                if json.load(response).get("status") != "ok":
                    raise RuntimeError("health")
            if installed:
                req = urllib.request.Request("http://127.0.0.1:8787/admin/devices/0/simple-mode", method="OPTIONS")
                with urllib.request.urlopen(req, timeout=3) as result:
                    if "POST" not in result.headers.get("Allow", ""):
                        raise RuntimeError("route")
            return
        except (OSError, ValueError, RuntimeError):
            time.sleep(1)
    raise RuntimeError("Dienst- oder Routenprüfung fehlgeschlagen.")


def backup_database(database, backup):
    # A running analysis server can update the WAL continuously. Hold a stable
    # read snapshot only during the copy, then release it before the check.
    target = backup / "provisioning.db"
    last_print = time.monotonic()
    last_progress = last_print
    copied = 0

    def progress(status, remaining, total):
        nonlocal last_progress, copied, last_print
        now = time.monotonic()
        if total - remaining > copied:
            copied = total - remaining
            last_progress = now
        if not remaining or now - last_print >= 10:
            print(f"Datenbank sichern: {copied * 100 // max(total, 1)} %", flush=True)
            last_print = now
        require(now - last_progress < 120, "Sicherung blockiert. Keine Änderung am Dienst.")

    def checking():
        nonlocal last_print
        now = time.monotonic()
        if now - last_print >= 10:
            print("Prüfe die Sicherung …", flush=True)
            last_print = now
        return 0

    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=20)) as src:
        src.execute("BEGIN")
        size = src.execute("PRAGMA page_size").fetchone()[0] * src.execute("PRAGMA page_count").fetchone()[0]
        require(shutil.disk_usage(backup).free > size + 64 * 1024**2, "Zu wenig Platz für die Sicherung.")
        print(f"Sichere Datenbank ({size / 1024**2:.1f} MiB) …", flush=True)
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst, pages=1024, progress=progress)
    print("Prüfe die gesicherte Datenbank …", flush=True)
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as dst:
        dst.set_progress_handler(checking, 100000)
        require(dst.execute("PRAGMA quick_check").fetchone()[0] == "ok", "Sicherung fehlerhaft.")


def apply(root, database, backups, files, *, card_only=False):
    if not files:
        health(True)
        print("Seniorenmodus bereits installiert.")
        return
    only_view = set(files) == {CARD} and (root / CARD).is_file()
    if card_only:
        require(only_view, "Erstinstallation oder weitere Änderungen erforderlich. Keine Änderung.")
    if only_view:
        # A layout-only refresh must never create or migrate database tables.
        health(True)
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as src:
            src.execute("SELECT policy, revision, reported FROM simple_mode_v1100 LIMIT 0")
        print("Nur die Gerätekarte wird aktualisiert.", flush=True)
    backups.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="simple-mode-" + time.strftime("%Y%m%d-%H%M%S-"), dir=backups))
    if not only_view:
        backup_database(database, backup)
    old = {}
    for rel in files:
        path = root / rel
        if path.exists():
            old[rel] = path.stat()
            (backup / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(path, backup / rel)
    print("Sicherung:", backup, flush=True)
    written = []
    try:
        for rel, content in files.items():
            write(root / rel, content, old.get(rel, (root / "wsgi.py").stat()))
            written.append(rel)
        restart()
        health(True)
    except BaseException as exc:
        # Keep new customer data intact even if the service accepted writes during restart.
        for rel in reversed(written):
            if rel in old:
                write(root / rel, (backup / rel).read_bytes(), old[rel])
            else:
                (root / rel).unlink(missing_ok=True)
        restart()
        health(False)
        raise RuntimeError("Installation zurückgenommen. Vorheriger Dienst läuft.") from exc
    print("Gerätekarte für Mobilgeräte aktualisiert. Dashboard läuft." if only_view else
          "Seniorenmodus installiert. In der Gerätekarte steht die Auswahl bereit.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--apply", action="store_true")
    action.add_argument("--card-only", action="store_true")
    args = parser.parse_args()
    require(ROOT.is_dir() and DATABASE.is_file(), "Bitte auf dem EpiMediaHub-Dashboard-Server starten.")
    if args.apply or args.card_only:
        require(os.geteuid() == 0, "Für die Installation ist root erforderlich.")
    with (ROOT / "wsgi.py").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        health(False)
        validate_database(DATABASE)
        files = plan(ROOT)
        print("Geprüft. Geänderte Dateien:", len(files))
        if args.apply or args.card_only:
            apply(ROOT, DATABASE, BACKUPS, files, card_only=args.card_only)


if __name__ == "__main__":
    main()
