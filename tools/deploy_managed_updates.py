#!/usr/bin/env python3
"""Deploy the already-reviewed update-control overlay, with preflight and file rollback."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path("/opt/epimediahub/provisioning")
BACKUP_ROOT = Path("/var/backups")
SERVICE = "epimediahub-provisioning.service"
HEALTH = "http://127.0.0.1:8787/health"
LOCAL = "http://127.0.0.1:8787"
HASHES = {
    "prepare_server_patch.py": "9f0283c23f42cc6b915d277836af062f86b96e0cbaac42c0933c97da9d62685e",
    "update_control.py": "de7fe4a0517b4747c21ade24f746b4f0d20d4ecbed87aedf401ab9de7363685f",
    "app_update_control.html": "79c35ddba28a153d40b855bc3ff92eeb2694c44103009a4aa617145d2124cf21",
    "test_update_control.py": "8ced01fffe83f57d02d71f3c3d6998c92eee28c47d61f62b1b6363e0aa84a2df",
}
SECURITY_HASH = "946bcd1e4382110f4934e68b6f3882a0f72895a08300ebce5e31961542dee20a"

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def service_property(key):
    return subprocess.check_output(["systemctl", "show", SERVICE, "-p", key, "--value"],
                                   text=True, timeout=10).strip()

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=5) as response:
            return response.status, response.read(4096)
    except urllib.error.HTTPError as error:
        return error.code, error.read(4096)

def healthy():
    try:
        status, body = request(HEALTH)
        return status == 200 and json.loads(body).get("status") == "ok" and service_property("ActiveState") == "active"
    except Exception:
        return False

def wait_healthy():
    for _ in range(25):
        if healthy():
            return True
        time.sleep(1)
    return False

def restart():
    subprocess.run(["systemctl", "restart", SERVICE], check=True, timeout=60)

def install_file(source, dest, mode_source):
    """Atomic replacement on the same filesystem, preserving ownership and mode."""
    st = mode_source.stat()
    fd, temp = tempfile.mkstemp(prefix=".epi-update-", dir=dest.parent)
    os.close(fd)
    try:
        shutil.copyfile(source, temp)
        os.chown(temp, st.st_uid, st.st_gid)
        os.chmod(temp, st.st_mode & 0o777)
        os.replace(temp, dest)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def get_db_path():
    # Use only the known provisioning DB expression and the actual service
    # environment. Never print or persist the service's other environment values.
    source = (ROOT / "app.py").read_text()
    require(re.search(r'BASE_DIR\s*=\s*Path\(os\.environ\.get\(["\']EPIMEDIAHUB_DATA_DIR["\']\s*,\s*["\']/var/lib/epimediahub["\']\s*\)\s*\)', source)
            and re.search(r'DB_PATH\s*=\s*BASE_DIR\s*/\s*["\']provisioning\.db["\']', source),
            "Datenbank-Konfiguration abweichend: Installation sicher abgebrochen.")
    pid = int(service_property("MainPID"))
    require(pid > 1, "Kein laufender Dashboard-Prozess.")
    value = next((v.split(b"=", 1)[1] for v in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
                  if v.startswith(b"EPIMEDIAHUB_DATA_DIR=")), b"/var/lib/epimediahub")
    directory = Path(os.fsdecode(value))
    require(directory.is_absolute(), "Datenbankverzeichnis nicht absolut.")
    path = (directory / "provisioning.db").resolve()
    require(path.is_file() and path.stat().st_size > 0, "Produktive Datenbank nicht gefunden.")
    return path

def backup_db(source, target):
    require(not target.exists(), "Backup-Datei existiert bereits.")
    with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=10)) as src:
        with contextlib.closing(sqlite3.connect(target, timeout=10)) as dst:
            src.backup(dst, pages=128, sleep=.05)
            require(dst.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok", "Datenbank-Backup nicht konsistent.")
    os.chmod(target, 0o600)

def test_copy(copy, stage):
    from flask import Flask
    module = load(stage / "update_control.py", "epi_update_preflight")
    security_path = ROOT / "dashboard_security.py"
    require(security_path.is_file() and sha(security_path) == SECURITY_HASH,
            "Dashboard-Sicherheitsmodul in anderer Version. Bitte vor Installation prüfen.")
    security = load(security_path, "epi_dashboard_security_preflight")
    app = Flask("update_preflight", template_folder=str(stage / "templates"))
    app.config.update(TESTING=True, SECRET_KEY=os.urandom(32))
    def db():
        con = sqlite3.connect(copy)
        con.row_factory = sqlite3.Row
        return con
    security.install(app)
    module.install(app, db)
    with contextlib.closing(db()) as con:
        require(con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0] == 0,
                "Bestehende Update-Kampagnen gefunden: Installation abgebrochen.")
    client = app.test_client()
    require(client.get("/admin/app-updates").status_code == 403, "Admin-Zugriff nicht geschützt.")
    require(client.post("/v1/device/app-update", json={"build": 2008, "version": "2.0.3"}).status_code == 401,
            "API-Zugriff ohne Geräte-Login nicht geschützt.")
    with client.session_transaction() as session:
        session["admin"] = True
    result = client.get("/admin/app-updates")
    require(result.status_code == 200 and b"App-Updates" in result.data and b"_dashboard_csrf" in result.data,
            "Admin-Seite oder CSRF-Integration fehlgeschlagen.")
    require(client.post("/admin/app-updates", data={"action":"stop_all"}).status_code == 403, "CSRF-Prüfung fehlgeschlagen.")
    with client.session_transaction() as session:
        form = {"action":"stop_all", "_dashboard_csrf":session["_dashboard_csrf"], "_epi_update_csrf":session["_epi_update_csrf"]}
    # Never activate any campaign, even on the test DB; exercise Not-Aus only on the copy.
    require(client.post("/admin/app-updates", data=form).status_code == 303, "Not-Aus-Test fehlgeschlagen.")
    with db() as con:
        require(con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0] == 0, "Kampagne unerwartet aktiv.")

def deploy(source, apply):
    require(os.geteuid() == 0, "Bitte als root ausführen.")
    require(service_property("WorkingDirectory") == str(ROOT), "Unerwartetes Dashboard-Verzeichnis.")
    require(healthy(), "Dashboard vor Installation nicht gesund.")
    for name, digest in HASHES.items():
        p = source / name
        require(p.is_file() and not p.is_symlink() and sha(p) == digest, f"Prüfsumme falsch: {name}")
    prepare = load(source / "prepare_server_patch.py", "epi_prepare_verified")
    with tempfile.TemporaryDirectory(prefix="epi-update-verify-", dir="/tmp") as workdir:
        work = Path(workdir)
        stage = work / "staged"
        prepare.prepare(ROOT, stage)
        rel = sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
        require(len(rel) == 4 and all((source/"staged"/p).is_file() and sha(stage/p)==sha(source/"staged"/p) for p in rel),
                "Dashboard seit Vorbereitung geändert; erneut vorbereiten.")
        old = [p for p in rel if (ROOT/p).exists()]
        new = [p for p in rel if not (ROOT/p).exists()]
        require(len(old)==2 and len(new)==2 and Path("wsgi.py") in old and Path("update_control.py") in new
                and Path("templates/app_update_control.html") in new and
                all((ROOT/p).is_file() and not (ROOT/p).is_symlink() for p in old) and
                not any((ROOT/p).is_symlink() for p in new), "Unerwartete Zieldateien: kein Überschreiben.")
        baseline = {p:sha(ROOT/p) for p in old}
        for p in rel:
            if p.suffix == ".py":
                compile((stage/p).read_bytes(), str(p), "exec")
        database = get_db_path()
        # Both backup and test copy are kept on the designated backup volume.
        backup_root=BACKUP_ROOT
        size=database.stat().st_size
        require(shutil.disk_usage(backup_root).free > 2*size + 128*1024*1024,
                "Nicht genügend Platz für Datenbank-Backup und Prüfung.")
        backup=Path(tempfile.mkdtemp(prefix="epimediahub-app-updates-",dir=backup_root))
        os.chmod(backup,0o700)
        for p in old:
            require(sha(ROOT/p)==baseline[p], "Live-Datei zwischenzeitlich verändert.")
            dest=backup/"files"/p
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/p,dest)
            st=(ROOT/p).stat()
            os.chown(dest,st.st_uid,st.st_gid)
        backup_db(database,backup/"provisioning.db")
        print(f"Backup gesichert: {backup}",flush=True)
        test_dir=Path(tempfile.mkdtemp(prefix="test-",dir=backup))
        try:
            test_db=test_dir/"provisioning.db"
            shutil.copy2(backup/"provisioning.db",test_db)
            test_copy(test_db,stage)
        finally:
            shutil.rmtree(test_dir)
        print("PASS: Datenbank-Kopie, Dashboard, CSRF, Geräte-API und Not-Aus",flush=True)
        if not apply:
            print("Nur Vorbereitung; Live-Dashboard unverändert.",flush=True)
            return
        require(healthy() and all(sha(ROOT/p)==baseline[p] for p in old) and
                all(not (ROOT/p).exists() for p in new), "Live-Stand hat sich verändert.")
        changed=[]
        restarted=False
        try:
            for p in sorted(rel,key=lambda p:p==Path("wsgi.py")):
                mode_source = ROOT/p if p in old else ROOT/("wsgi.py" if p.suffix==".py" else str(next(q for q in old if q.suffix==".html")))
                changed.append(p)
                install_file(stage/p,ROOT/p,mode_source)
            restarted=True
            restart()
            require(wait_healthy(), "Dashboard nach Neustart nicht gesund.")
            code, _ = request(LOCAL+"/admin/app-updates")
            require(code==403, f"Lokale Admin-Schutzprüfung: HTTP {code}, erwartet 403.")
            code, _ = request(LOCAL+"/v1/device/app-update", b'{"build":2008,"version":"2.0.3"}')
            require(code==401, f"Lokale Geräte-API-Prüfung: HTTP {code}, erwartet 401.")
            with contextlib.closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True, timeout=5)) as con:
                require(con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0] == 0,
                        "Unerwartete aktive Update-Kampagne: Installation zurückgerollt.")
        except BaseException:
            print("FEHLER: Stelle Originaldateien wieder her.",flush=True)
            for p in reversed(changed):
                if p in old:
                    original=backup/"files"/p
                    install_file(original,ROOT/p,original)
                else:
                    (ROOT/p).unlink(missing_ok=True)
            if restarted:
                restart()
                require(wait_healthy(), "Rollback: Dashboard nicht gesund. Backup erhalten.")
            # Additive empty tables may remain; never restore a whole live DB
            # over new customer activity merely to undo the route change.
            print("Rollback abgeschlossen; Originaldateien aktiv.",flush=True)
            raise
        print("PASS: Dashboard läuft, Admin-Zugang geschützt, Geräte-API lokal geschützt.",flush=True)
        try:
            code, _=request("https://api.epimediahub.com/v1/device/app-update", b'{"build":2008,"version":"2.0.3"}')
            if code==401:
                print("PASS: Öffentliche Geräte-API erreichbar und geschützt.",flush=True)
            else:
                print(f"HINWEIS: Öffentliche Geräte-API HTTP {code}; Reverse-Proxy vor App-Freigabe prüfen.",flush=True)
        except Exception:
            print("HINWEIS: Öffentliche Geräte-API vom Server nicht prüfbar; vor App-Freigabe prüfen.",flush=True)
        print("INSTALLATION ABGESCHLOSSEN. Keine Update-Kampagne aktiviert.",flush=True)

def main():
    if len(sys.argv)!=3 or sys.argv[2] not in ("--check","--apply"):
        raise SystemExit("Usage: deploy_managed_updates.py PREPARED_DIRECTORY --check|--apply")
    os.umask(0o077)
    def interrupted(signum, frame):
        raise RuntimeError(f"Signal {signum}: Abbruch")
    for s in (signal.SIGTERM,signal.SIGHUP):
        signal.signal(s,interrupted)
    with open("/run/lock/epimediahub-app-updates.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        deploy(Path(sys.argv[1]).resolve(),sys.argv[2]=="--apply")

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        # Validation errors deliberately contain no private DB or environment data.
        print("ABBRUCH:",type(exc).__name__,str(exc))
        sys.exit(1)
