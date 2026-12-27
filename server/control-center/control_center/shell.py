"""Gemeinsamer Rahmen: Vorlagen, Navigation, Weiterleitungen, Sitzungsschutz.

Bestehende Vorlagen werden nur ersetzt, wenn ihr Inhalt exakt der Fassung
entspricht, gegen die das Redesign entwickelt wurde (baseline.json). Weicht die
Live-Datei ab, bleibt sie unverändert in Betrieb und der Systemstatus nennt sie.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from pathlib import Path
from types import SimpleNamespace

from flask import flash, redirect, request, session, url_for
from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader

HERE = Path(__file__).resolve().parent
ADMIN_MAX_AGE = 12 * 3600
ANCHOR = re.compile(r"(customer|device|reseller)-(\d+)\Z")

NAV = {
    "admin": [
        ("Übersicht", "/admin", "home", True), ("Support", "/admin/support", "support", True),
        ("Kunden", "/admin/kunden", "users", True), ("Geräte", "/admin/geraete", "device", False),
        ("Reseller", "/admin/reseller", "shop", False), ("Lizenzen", "/admin/credits", "key", False),
        ("VPN", "/admin/vpn", "shield", False), ("App-Updates", "/admin/app-updates", "update", False),
        ("Fernwartung", "/admin/epicare", "tool", False), ("EpiScene", "/admin/skip", "scene", False),
        ("Nachrichten", "/admin/nachrichten", "message", False), ("Mitteilungen", "/admin/mitteilungen", "bell", True),
        ("Domainwechsel", "/admin/domainwechsel", "globe", False), ("System", "/admin/system", "pulse", False)],
    "reseller": [
        ("Übersicht", "/reseller", "home", True), ("Support", "/reseller/support", "support", True),
        ("Kunden", "/reseller/kunden", "users", True), ("Geräte", "/reseller/geraete", "device", False),
        ("Lizenzen", "/reseller/credits", "key", False), ("VPN", "/reseller/vpn", "shield", False), ("Nachrichten", "/reseller/nachrichten", "message", False),
        ("Mitteilungen", "/reseller/mitteilungen", "bell", True)],
}
ALSO_ACTIVE = {"/admin/system": ("/admin/diagnostics",)}


def install_templates(app):
    baseline = json.loads((HERE / "baseline.json").read_text())
    folder = Path(app.root_path) / (app.template_folder or "templates")
    replaced, kept = {}, []
    for name, accepted in baseline.items():
        live = folder / name
        source = HERE / "templates/overrides" / name
        if live.is_file() and hashlib.sha256(live.read_bytes()).hexdigest() in accepted:
            replaced[name] = source.read_text(encoding="utf-8")
        elif live.is_file():
            kept.append(name)
    app.jinja_loader = ChoiceLoader([DictLoader(replaced), FileSystemLoader(HERE / "templates"), app.jinja_loader])
    app.extensions["control_center_templates"] = {"replaced": sorted(replaced), "kept": sorted(kept)}


def dashboard_context(app):
    """Zusatzdaten der vorhandenen Module holen (VPN, Seniorenmodus, Jahreslizenz, EPG).

    Diese Module liefern ihre Werte nur für den Endpunkt "dashboard" unter
    "/admin". Für die Detailseiten wird genau das kurz nachgebildet, damit auch
    später ergänzte Module ohne Anpassung funktionieren.
    """
    path, rule = request.path, request.url_rule
    context = {}
    try:
        request.path, request.url_rule = "/admin", SimpleNamespace(endpoint="dashboard")
        app.update_template_context(context)
    finally:
        request.path, request.url_rule = path, rule
    for key in ("request", "session", "g", "cc"):
        context.pop(key, None)
    return context


def role():
    if request.path.startswith("/reseller") and session.get("reseller_id"):
        return "reseller"
    if request.path.startswith("/admin") and session.get("admin"):
        return "admin"
    return None


def install_shell(app, db, support):
    @app.context_processor
    def shell_context():
        who = role()
        if not who or getattr(request.url_rule, "endpoint", None) == "static":
            return {"cc": None}
        reseller = int(session["reseller_id"]) if who == "reseller" else None
        from .i18n import tr
        name = tr("Administrator")
        if reseller is not None:
            with db() as con:
                row = con.execute("SELECT name,branding_name FROM resellers WHERE id=? AND enabled=1", (reseller,)).fetchone()
            if row is None:
                return {"cc": None}
            name = row["branding_name"] or row["name"]

        def active(href):
            paths = (href, *ALSO_ACTIVE.get(href, ()))
            return any(request.path == p or (p not in ("/admin", "/reseller") and request.path.startswith(p + "/")) for p in paths)
        try:
            todo = support.counts(reseller)["todo"]
        except Exception:       # Support-Ausfall darf die Verwaltung nicht blockieren
            app.logger.exception("control center: support counts unavailable")
            todo = None
        try:
            unread = app.extensions["control_center_messages"].unread(reseller)
        except Exception:
            unread = 0
        return {"cc": {"message_count": unread, "message_url": f"/{who}/nachrichten/ungelesen", "role": who, "name": name, "todo": todo, "home": "/" + who,
                       "nav": [dict(label=tr(l), href=h, icon=i, primary=p, active=active(h)) for l, h, i, p in NAV[who]],
                       "logout": url_for("logout" if who == "admin" else "v080_reseller_logout"),
                       "alerts": f"/{who}/support/hinweise"}}

    @app.after_request
    def drilldown_redirects(response):
        """Alte Formularziele wie /admin#device-5 auf die neue Detailseite führen."""
        if request.method != "POST" or response.status_code not in (301, 302, 303):
            return response
        base, _, anchor = response.headers.get("Location", "").partition("#")
        if base not in ("/admin", "/reseller") or request.path in ("/admin/login", "/reseller/login"):
            return response
        match = ANCHOR.match(anchor)
        target = None
        if match and not (match[1] == "reseller" and base == "/reseller"):
            target = f"{base}/{ {'customer': 'kunden', 'device': 'geraete', 'reseller': 'reseller'}[match[1]] }/{match[2]}"
        elif anchor == "resellers":
            target = "/admin/reseller"
        elif anchor == "pair-device":
            target = base + "/geraete#verbinden"
        else:
            hit = re.search(r"/(customers|devices)(?:/(\d+))?(?:/|$)", request.path)
            if hit:
                target = f"{base}/{'kunden' if hit[1] == 'customers' else 'geraete'}"
                if hit[1] == "devices" and hit[2] and not request.path.endswith("/delete"):
                    target += "/" + hit[2]
        if target:
            response.headers["Location"] = target
        return response


def install_session_guard(app, db, admin_password):
    """Sitzungen an das aktuelle Passwort binden und zeitlich begrenzen.

    Flask-Sitzungen liegen nur im Cookie. Ohne diese Bindung bliebe ein
    gestohlenes Cookie nach einem Passwortwechsel weiter gültig.
    """
    def mark(value):
        return hmac.new(str(app.secret_key).encode(), ("cc-session:" + value).encode(), hashlib.sha256).hexdigest()[:32]

    def reseller_mark(reseller):
        with db() as con:
            row = con.execute("SELECT password_hash FROM resellers WHERE id=? AND enabled=1", (reseller,)).fetchone()
        return mark(row["password_hash"]) if row else None

    @app.before_request
    def session_guard():
        path = request.path
        if path in ("/admin/login", "/reseller/login"):
            return None
        mobile = path.startswith("/admin/mobile")      # private Admin-App: eigene Fehlerantwort, keine Zeitgrenze
        if path.startswith("/admin") and session.get("admin"):
            valid = hmac.compare_digest(str(session.get("cc_admin", "")), mark(admin_password())) and \
                (mobile or time.time() - float(session.get("cc_admin_at", 0)) < ADMIN_MAX_AGE)
            if not valid:
                for key in ("admin", "cc_admin", "cc_admin_at"):
                    session.pop(key, None)
                if mobile:
                    return None
                flash("Bitte erneut anmelden.", "info")
                return redirect(url_for("login"))
        if path.startswith("/reseller") and session.get("reseller_id"):
            current = reseller_mark(int(session["reseller_id"]))
            if current is None or not hmac.compare_digest(str(session.get("cc_reseller", "")), current):
                session.pop("reseller_id", None)
                session.pop("cc_reseller", None)
                return redirect(url_for("v080_reseller_login"))
        return None

    @app.after_request
    def stamp_session(response):
        if request.method == "POST" and response.status_code in (302, 303):
            if request.path == "/admin/login" and session.get("admin"):
                session.pop("reseller_id", None)       # eine Sitzung hat genau eine Rolle
                session["cc_admin"], session["cc_admin_at"] = mark(admin_password()), int(time.time())
            elif request.path == "/reseller/login" and session.get("reseller_id"):
                session["cc_reseller"] = reseller_mark(int(session["reseller_id"]))
        return response
