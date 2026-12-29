#!/usr/bin/env python3
"""Baut aus dem AKTUELLEN Provisioning-Stand ein prüfbares Staging-Overlay.

Liest die Quelle nur, startet nichts neu und ändert keine Datenbank.
Aufruf: prepare_control_center.py AKTUELLES_PROVISIONING NEUES_STAGING
"""
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent.parent
MARKER = "# EpiMediaHub Control Center 2.1"
NEEDS = {"app.py", "dashboard_v080.py", "dashboard_security.py", "license_api.py", "update_control.py",
         "epicare_service/store.py", "epicare_service/routes.py", "templates/brand_mark_v081.html", "templates/playlist_form_v070.html"}
SYMBOLS = {"dashboard_v080.py": ("_dashboard_rows", "_reseller_guard", "_usage", "ADMIN_PUBLIC_HOST", "RESELLER_PUBLIC_HOST"),
           "update_control.py": ("authenticate", "campaign"), "epicare_service/store.py": ("validate_command", "class Store", "_remote_allowed", "_audit")}


def prepare(source, dest):
    if dest.exists():
        raise SystemExit("Bitte ein neues, leeres Staging-Verzeichnis angeben.")
    missing = [n for n in sorted(NEEDS) if not (source / n).is_file()]
    if missing:
        raise SystemExit("Es fehlen erwartete Dateien: " + ", ".join(missing))
    for name, symbols in SYMBOLS.items():
        text = (source / name).read_text(encoding="utf-8")
        for symbol in symbols:
            if symbol not in text:
                raise SystemExit(f"{name} enthält {symbol} nicht mehr. Bitte zuerst abgleichen.")
    wsgi = (source / "wsgi.py").read_text(encoding="utf-8")
    if MARKER in wsgi or (source / "control_center").exists():
        raise SystemExit("Control Center ist bereits integriert.")
    if len(re.findall(r"^install_epicare\(app,\s*db\)\s*$", wsgi, re.M)) != 1:
        raise SystemExit("Geprüfte EpiCare-Integration in wsgi.py nicht gefunden.")
    for name in ("control-center.css", "control-center.js"):
        if (source / "static" / name).exists():
            raise SystemExit("Datei existiert bereits: static/" + name)
    dashboard = (source / "dashboard_v080.py").read_text(encoding="utf-8")
    old = (
        '            con.execute(\n'
        '                "INSERT INTO activations(customer_id,code_hash,token_hash,expires_at,created_at) VALUES(?,?,?,?,?)",\n'
        '                (customer_id, digest(raw), digest(token), iso(expires), iso(utcnow())),\n'
        '            )\n'
        '            _audit(con, "reseller", rid, "create", "activation", None, customer_id=customer_id)'
    )
    new = old.replace("            con.execute(", "            activation_id = con.execute(", 1).replace(
        '            )\n            _audit', '            ).lastrowid\n            _audit', 1).replace(
        '"activation", None,', '"activation", activation_id,', 1)
    if dashboard.count(old) != 1:
        raise SystemExit("Aktivierungscode-Pfad weicht ab; exakte Audit-ID vor Installation abgleichen.")
    dest.mkdir(parents=True)
    (dest / "dashboard_v080.py").write_text(dashboard.replace(old, new, 1), encoding="utf-8")
    shutil.copytree(HERE / "control_center", dest / "control_center", ignore=shutil.ignore_patterns("__pycache__", "static"))
    shutil.copytree(HERE / "control_center/static", dest / "static")
    (dest / "wsgi.py").write_text(wsgi.rstrip() + f"\n\n{MARKER}\nfrom control_center import install as install_control_center\ninstall_control_center(app, db)\n", encoding="utf-8")
    baseline = json.loads((HERE / "control_center/baseline.json").read_text())
    differ = [n for n, ok in baseline.items() if (source / "templates" / n).is_file()
              and hashlib.sha256((source / "templates" / n).read_bytes()).hexdigest() not in ok]
    print("Staging erstellt:", dest)
    print("Vorlagen, die vom geprüften Stand abweichen und deshalb NICHT ersetzt werden:", ", ".join(differ) or "keine")
    return differ


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
