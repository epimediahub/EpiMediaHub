"""Isolierte Instanz aus dem Übergabepaket zusammensetzen und mit synthetischen Daten füllen.

Nutzt die vorhandenen prepare-Skripte (App-Updates, EpiCare) und danach das neue.
Nicht gelieferte Module werden nur für den Test durch Platzhalter ersetzt.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
STUBS = {"vpn_galabox_remote_vault.py": "", "skip_analysis_accounts.py": "def migrate(con): pass\ndef summaries(con): return {}\n",
         "qrcode.py": "from PIL import Image\ndef make(value): return Image.new('RGB', (220, 220), 'white')\n"}
TOKENS = {}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assemble(handoff, root, control_center=True):
    live = os.environ.get("EPI_LIVE_SOURCE")
    if live:
        root = Path(root)
        app, stubs = root / "app", root / "stubs"
        shutil.copytree(live, app)
        if control_center:
            _load(PKG / "tools/prepare_control_center.py", "prep_cc").prepare(app, root / "s3")
            shutil.copytree(root / "s3", app, dirs_exist_ok=True)
        stubs.mkdir()
        # Real live dependencies only. No substitutes or synthetic logo.
        return app, stubs
    handoff, root = Path(handoff), Path(root)
    app, server = root / "app", handoff / "02_current_repo_overlays/server"
    shutil.copytree(handoff / "01_server_snapshot_2026-12-15/provisioning", app)
    _load(server / "app-update-control/prepare_server_patch.py", "prep_update").prepare(app, root / "s1")
    shutil.copytree(root / "s1", app, dirs_exist_ok=True)
    _load(server / "epicare/prepare_epicare.py", "prep_care").prepare(app, server / "epicare", root / "s2")
    shutil.copytree(root / "s2", app, dirs_exist_ok=True)
    if control_center:
        _load(PKG / "tools/prepare_control_center.py", "prep_cc").prepare(app, root / "s3")
        shutil.copytree(root / "s3", app, dirs_exist_ok=True)
    stubs = root / "stubs"
    stubs.mkdir()
    for name, text in STUBS.items():
        if name == "qrcode.py" and importlib.util.find_spec("qrcode"):
            continue
        if not (app / name).exists():
            (stubs / name).write_text(text)
    logo = app / "static/epimediahub-brand.png"
    if not logo.exists():       # echte Logodatei fehlt im Paket: neutraler Platzhalter nur für den Test
        from PIL import Image, ImageDraw, ImageFont
        image = Image.new("RGBA", (780, 260), (0, 0, 0, 0))
        try:
            font = ImageFont.load_default(96)
        except TypeError:
            font = None
        ImageDraw.Draw(image).text((0, 70), "[Logo live]", fill=(244, 247, 251, 255), font=font)
        image.save(logo)
    return app, stubs


def boot(handoff, question_build="0", control_center=True, root=None):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    root = Path(root or tempfile.mkdtemp(prefix="epi-cc-"))
    app, stubs = assemble(handoff, root, control_center)
    data = root / "data"
    (data / "epicare").mkdir(parents=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)   # Wegwerfschlüssel für den Test
    pem = data / "epicare/signer.pem"
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    pem.chmod(0o600)
    os.environ.update(EPIMEDIAHUB_DATA_DIR=str(data), EPIMEDIAHUB_ADMIN_PASSWORD="test-admin-passwort", EPIMEDIAHUB_SECRET_KEY="nur-fuer-tests-" * 3,
                      EPIMEDIAHUB_SECURE_COOKIES="0", EPIMEDIAHUB_SUPPORT_QUESTION_BUILD=str(question_build))
    sys.path[:0] = [str(app), str(stubs)]
    import wsgi
    wsgi.app.testing = True
    wsgi.app.extensions["test_root"] = root
    return wsgi.app


def seed(app, bulk=0):
    """Zwei aktive Reseller, ein gesperrter, Direktkunden und alle Grenzfälle der Zuordnung."""
    from werkzeug.security import generate_password_hash
    from app import db, iso, utcnow
    from datetime import timedelta
    now, later = iso(utcnow()), iso(utcnow() + timedelta(days=5))
    ids = {}
    with db() as con:
        for key, name, enabled in (("A", "TV-Service Nord", 1), ("B", "Rossi Elettronica", 1), ("X", "Alt-Partner", 0)):
            ids["r" + key] = con.execute("""INSERT INTO resellers(name,username,password_hash,enabled,customer_limit,device_limit,branding_name,created_at,updated_at,credit_price_cents)
                VALUES(?,?,?,?,?,?,?,?,?,?)""", (name, "reseller-" + key.lower(), generate_password_hash("passwort-" + key), enabled, 50 if key == "A" else 0, 0, "", now, now, 650)).lastrowid
        for rid, amount in ((ids["rA"], 25), (ids["rB"], 3)):
            con.execute("INSERT INTO credit_transactions(reseller_id,amount,kind,note,created_at) VALUES(?,?,'purchase','Credit-Bestellung bezahlt',?)", (rid, amount, now))
        con.execute("INSERT INTO credit_orders(reseller_id,credits,amount_cents,status,created_at) VALUES(?,25,16250,'PENDING',?)", (ids["rA"], now))

        def customer(key, name, owner, device_name, platform="firetv", seller="same", annual=False):
            cid = con.execute("INSERT INTO customers(name,config_json,created_at,reseller_id) VALUES(?,'{}',?,?)", (name, now, owner)).lastrowid
            did = device(key, cid, device_name, platform)
            sold(key, did, cid, owner if seller == "same" else seller, annual)
            con.execute("INSERT INTO customer_playlists(customer_id,name,config_json,created_at,updated_at) VALUES(?,?,?,?,?)",
                        (cid, "Demo-Playlist", '{"playlist_type":"M3U","playlist_name":"Demo-Playlist","playlist_url":"https://demo.invalid/liste?username=GEHEIM-NUTZER&password=GEHEIM-PASSWORT"}', now, now))
            ids["c" + key], ids["d" + key] = cid, did

        def device(key, cid, name, platform):
            token = f"synthetisches-geraet-{key}-0123456789abcdef"
            TOKENS[key] = token
            return con.execute("""INSERT INTO devices(customer_id,device_id,platform,session_token_hash,enabled,created_at,display_name,config_version,applied_config_version)
                VALUES(?,?,?,?,1,?,?,1,?)""", (cid, f"DEMO-{key}-7f3a91", platform, hashlib.sha256(token.encode()).hexdigest(), now, name, 0 if key == "A2" else 1)).lastrowid

        def sold(key, did, cid, seller, annual):
            sid = con.execute("""INSERT INTO license_subjects(trial_key_hash,current_device_id,platform,trial_started_at,trial_expires_at,created_at,last_seen_at)
                VALUES(?,?,'android',?,?,?,?)""", (f"hash-{key}", f"DEMO-{key}-7f3a91", now, later, now, now)).lastrowid
            if seller != "trial":
                con.execute("""INSERT INTO lifetime_licenses(subject_id,reseller_id,customer_id,activated_device_id,status,source,activated_at)
                    VALUES(?,?,?,?,'ACTIVE',?,?)""", (sid, seller, cid, f"DEMO-{key}-7f3a91", "credit" if seller else "retail", now))
            if annual:
                con.execute("INSERT INTO annual_device_licenses(device_id,granted_at,expires_at,bound_trial_key_hash) VALUES(?,?,?,?)",
                            (f"DEMO-{key}-7f3a91", now, iso(utcnow() + timedelta(days=300)), f"hash-{key}"))
        A, B, X = ids["rA"], ids["rB"], ids["rX"]
        customer("A1", "Familie Hinterberger-Schönfelder", A, "Fire TV Wohnzimmer")
        customer("A2", "Giovanna Di Bartolomeo", A, "Televisore camera da letto", "androidtv")
        customer("B1", "Karl Meister", B, "Fire TV Küche")
        customer("D1", "Ingrid Sommer", None, "Fernseher Ingrid")
        customer("K1", "Umzug Konflikt", B, "Fire TV Keller", seller=A)
        customer("T1", "Testkunde ohne Kauf", A, "Handy", "android", seller="trial")
        customer("J1", "Jahreslizenz Kunde", A, "Stick Jahr", seller="trial", annual=True)
        customer("X1", "Kunde vom Alt-Partner", X, "Fire TV Alt")
        unassigned = con.execute("SELECT id FROM customers WHERE name='__EPIMEDIAHUB_UNASSIGNED__'").fetchone()
        if unassigned:
            ids["dU"] = device("U", unassigned[0], "", "firetv")
        for n in range(bulk):
            customer(f"Z{n:04d}", f"Kunde {n:04d}", (A, B, None)[n % 3], "Fire TV")
    return ids


def care(client, key, action, payload=None, path="/v1/device/epicare"):
    body = {"action": action, "payload": payload or {}} if path.endswith("epicare") else payload
    return client.post(path, json=body, headers={"Authorization": "Bearer " + TOKENS[key]})


def hello(client, key, build=2100, version="2.1.0"):
    return care(client, key, "hello", {"build": build, "version": version, "platform": "fire_tv"})


def report(client, key, issue="live_unavailable", error="http_unavailable", rid=None):
    import secrets
    rid = rid or secrets.token_hex(16)
    r = care(client, key, "report", {"id": rid, "issue": issue, "confirmed": True, "diagnostic": {
        "platform": "fire_tv", "version": "2.1.0", "build": 2100, "network": "wifi", "free_mb": 1240, "error": error, "vpn": False, "playback": True}})
    return rid, r


def login(app, role, password=None):
    c = app.test_client()
    path = "/admin/login" if role == "admin" else "/reseller/login"
    c.get(path)
    with c.session_transaction() as s:
        token = s["_dashboard_csrf"]
    data = {"_dashboard_csrf": token, "password": password or ("test-admin-passwort" if role == "admin" else "passwort-" + role)}
    if role != "admin":
        data["username"] = "reseller-" + role.lower()
    c.post(path, data=data)
    return c


def post(client, path, **data):
    with client.session_transaction() as s:
        data["_dashboard_csrf"] = s.get("_dashboard_csrf", "")
        data.setdefault("_epicare_csrf", s.get("_epicare_csrf", ""))
    return client.post(path, data=data)
