"""Startseiten und Detailansichten. Schreibende Aktionen bleiben bei den vorhandenen Routen."""
from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import abort, redirect, render_template, request, session, url_for

from . import catalog as K
from . import routing
from .shell import dashboard_context
from .support_store import OPEN_SQL

PER_PAGE = 25
ACTIONS = {
    "admin": dict(create_customer="v070_create_customer", rename_customer="v070_rename_customer", delete_customer="v073_delete_customer",
                  add_playlist="v076_add_customer_playlist", update_playlist="v076_update_customer_playlist",
                  delete_playlist="v076_delete_customer_playlist", activation="web_activation", claim="v073_claim_pairing",
                  rename_device="v074_rename_device", sync_device="v070_sync_device", delete_device="v074_delete_device"),
    "reseller": dict(create_customer="v080_reseller_create_customer", rename_customer="v080_reseller_rename_customer",
                     delete_customer="v080_reseller_delete_customer", add_playlist="v080_reseller_add_playlist",
                     update_playlist="v080_reseller_update_playlist", delete_playlist="v080_reseller_delete_playlist",
                     activation="v080_reseller_activation", claim="v080_reseller_claim_pairing",
                     rename_device="v080_reseller_rename_device", sync_device="v080_reseller_sync_device",
                     delete_device="v080_reseller_delete_device"),
}
BERLIN = ZoneInfo("Europe/Berlin")


def when(value):
    """Zeitpunkt aus Unixzeit oder ISO-Text, immer deutsche Zeit."""
    if value in (None, "", 0):
        return "unbekannt"
    try:
        moment = (datetime.fromtimestamp(value, BERLIN) if isinstance(value, (int, float))
                  else datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(BERLIN))
        return moment.strftime("%d.%m.%Y, %H:%M")
    except (ValueError, OverflowError, OSError):
        return str(value)


def short(value):
    """Kurzform für Listen: heute nur die Uhrzeit, sonst Datum."""
    text = when(value)
    if len(text) != 17:
        return text
    now = datetime.now(BERLIN)
    return "heute, " + text[12:] if text[:10] == now.strftime("%d.%m.%Y") else text[:6] + ", " + text[12:] if text[6:10] == str(now.year) else text[:10]


def amount(n, one, many):
    return f"{n} {one if n == 1 else many}"


def platform(value):
    names = {"firetv": "Fire TV", "fire_tv": "Fire TV", "androidtv": "Android TV", "android_tv": "Android TV", "android": "Android",
             "android-mobile": "Android Handy", "android_mobile": "Android Handy"}
    return names.get(str(value or "").lower(), str(value or "Unbekannt").capitalize())


def install_pages(app, db, store, support):
    from dashboard_v080 import _dashboard_rows, _reseller_guard, _usage, ADMIN_PUBLIC_HOST, RESELLER_PUBLIC_HOST  # noqa: F401
    from app import web_auth
    app.add_template_filter(when, "cc_when")
    app.add_template_filter(short, "cc_short")
    app.add_template_filter(platform, "cc_platform")
    app.add_template_global(amount, "cc_n")
    app.add_template_filter(lambda text: json.loads(text or "{}"), "cc_json")
    app.add_template_global(K, "K")
    app.add_template_global(routing.REASONS, "K_REASONS")

    @app.context_processor
    def epicare_names():
        """Klarnamen statt nackter Nummern in der Fernwartung, nur für den Admin."""
        if getattr(request.url_rule, "endpoint", "") != "epicare_dashboard" or not session.get("admin"):
            return {}
        with db() as con:
            return {"cc_names": {r["id"]: {"device": r["display_name"] or r["device_id"], "customer": r["name"]} for r in con.execute(
                "SELECT d.id,d.display_name,d.device_id,c.name FROM devices d JOIN customers c ON c.id=d.customer_id WHERE c.name<>?", (routing.UNASSIGNED,))}}

    def guard(role):
        """(reseller_id | None, Weiterleitung | None)"""
        if role == "admin":
            return None, web_auth()
        row, denied = _reseller_guard(db)
        return (int(row["id"]) if row else None), denied

    def act(role):
        return lambda name, value=None, **kw: url_for(ACTIONS[role][name], **({} if value is None else {
            {"customer": "customer_id", "playlist": "playlist_id", "device": "device_id"}[
                "playlist" if name in ("update_playlist", "delete_playlist") else "device" if name.endswith("_device") else "customer"]: value}), **kw)

    def page_number():
        try:
            return max(1, min(100000, int(request.args.get("seite", "1"))))
        except ValueError:
            return 1

    def own(role, reseller):
        return ("AND c.reseller_id=?", (reseller,)) if role == "reseller" else ("", ())

    def open_cases(column, ids, reseller):
        """Offene Fälle je Kunde/Gerät, für Reseller nur die eigenen."""
        if not ids:
            return {}
        marks = ",".join("?" for _ in ids)
        scope, params = ("AND reseller=?", (reseller,)) if reseller is not None else ("", ())
        with store.tx() as c:
            return dict(c.execute(f"SELECT {column},COUNT(*) FROM cc_cases WHERE status IN {OPEN_SQL} AND {column} IN ({marks}) {scope} GROUP BY {column}",
                                  (*ids, *params)).fetchall())

    # ---------- Startseite ----------
    def home(role):
        reseller, denied = guard(role)
        if denied:
            return denied
        scope, params = own(role, reseller)
        with db() as con:
            one = lambda sql, p=(): con.execute(sql, p).fetchone()[0]
            base = f"FROM devices d JOIN customers c ON c.id=d.customer_id WHERE c.name<>? {scope}"
            facts = {"customers": one(f"SELECT COUNT(*) FROM customers c WHERE c.name<>? {scope}", (routing.UNASSIGNED, *params)),
                     "devices": one(f"SELECT COUNT(*) {base}", (routing.UNASSIGNED, *params)),
                     "sync_error": one(f"SELECT COUNT(*) {base} AND d.last_sync_status='error'", (routing.UNASSIGNED, *params)),
                     "sync_pending": one(f"SELECT COUNT(*) {base} AND COALESCE(d.applied_config_version,0)<>COALESCE(d.config_version,1)", (routing.UNASSIGNED, *params))}
            tasks = []
            if role == "admin":
                facts["unassigned"] = one("SELECT COUNT(*) FROM devices d JOIN customers c ON c.id=d.customer_id WHERE c.name=?", (routing.UNASSIGNED,))
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "credit_orders" in tables:
                    facts["orders"] = one("SELECT COUNT(*) FROM credit_orders WHERE status='PENDING'")
                if "vpn_orders" in tables:
                    facts["vpn_orders"] = one("SELECT COUNT(*) FROM vpn_orders WHERE status='PENDING'")
                for key, text, href in (("unassigned", "Geräte ohne Kunden", "/admin/geraete?filter=offen"),
                                        ("orders", "Offene Credit-Bestellungen", "/admin/credits#bestellungen"),
                                        ("vpn_orders", "Offene VPN-Bestellungen", "/admin/vpn#credits"),
                                        ("sync_error", "Geräte mit Sync-Fehler", "/admin/geraete?filter=fehler")):
                    if facts.get(key):
                        tasks.append((facts[key], text, href))
            else:
                r = con.execute("SELECT * FROM resellers WHERE id=?", (reseller,)).fetchone()
                facts["credits"] = one("SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE reseller_id=?", (reseller,))
                facts["customer_limit"], facts["device_limit"] = r["customer_limit"], r["device_limit"]
                if facts["sync_error"]:
                    tasks.append((facts["sync_error"], "Geräte mit Sync-Fehler", "/reseller/geraete?filter=fehler"))
                if facts["credits"] < 1:
                    tasks.append(("0", "Credits: neue Lifetime-Lizenzen sind erst nach einer Bestellung möglich", "/reseller/credits"))
        context = {}
        if role == "admin":
            context["incidents"] = [i for i in support.incidents() if i["customers"] >= 2][:5]
        return render_template("cc/home.html", role=role, facts=facts, tasks=tasks, counts=support.counts(reseller),
                               cases=decorate(support.queue(reseller, "todo", 6), reseller), **context)

    def decorate(rows, reseller):
        """Kunden- und Gerätenamen aus der Bestandsdatenbank ergänzen, für Reseller nur bei eigener Zuordnung."""
        ids = sorted({r["device"] for r in rows})
        names = {}
        with db() as con:
            for start in range(0, len(ids), 500):
                part = ids[start:start + 500]
                for d in con.execute(f"""SELECT d.id,d.display_name,d.device_id,d.platform,c.id customer,c.name,c.reseller_id FROM devices d
                        JOIN customers c ON c.id=d.customer_id WHERE d.id IN ({','.join('?' for _ in part)})""", part):
                    names[d["id"]] = d
            sellers = {r["id"]: r["name"] for r in con.execute("SELECT id,name FROM resellers")} if reseller is None else {}
        for r in rows:
            d = names.get(r["device"])
            visible = d is not None and d["customer"] == r["customer"] and (reseller is None or d["reseller_id"] == reseller)
            r["customer_name"] = d["name"] if visible else "Nicht mehr zugeordnet"
            r["device_name"] = (d["display_name"] or d["device_id"]) if visible else "Gerät entfernt"
            r["linked"] = visible
            r["reseller_name"] = sellers.get(r["reseller"]) if reseller is None else None
        return rows

    app.extensions["control_center_decorate"] = decorate

    # ---------- Kunden ----------
    def customers(role):
        reseller, denied = guard(role)
        if denied:
            return denied
        term = request.args.get("q", "").strip()[:80]
        scope, params = own(role, reseller)
        where, params = f"c.name<>? {scope}", [routing.UNASSIGNED, *params]
        owner = request.args.get("reseller", "") if role == "admin" else ""
        if owner == "direkt":
            where += " AND c.reseller_id IS NULL"
        elif owner.isdecimal() and len(owner) < 10:
            where += " AND c.reseller_id=?"
            params.append(int(owner))
        if term:
            like = "%" + term.casefold().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where += """ AND (epi_casefold(c.name) LIKE ? ESCAPE '\\' OR EXISTS(SELECT 1 FROM devices x WHERE x.customer_id=c.id
                AND (epi_casefold(x.display_name) LIKE ? ESCAPE '\\' OR epi_casefold(x.device_id) LIKE ? ESCAPE '\\'))
                OR EXISTS(SELECT 1 FROM customer_playlists p WHERE p.customer_id=c.id AND epi_casefold(p.name) LIKE ? ESCAPE '\\'))"""
            params += [like] * 4
        page = page_number()
        with db() as con:
            total = con.execute(f"SELECT COUNT(*) FROM customers c WHERE {where}", params).fetchone()[0]
            rows = [dict(r) for r in con.execute(f"""SELECT c.id,c.name,c.enabled,r.name reseller_name,
                (SELECT COUNT(*) FROM devices d WHERE d.customer_id=c.id) devices,
                (SELECT COUNT(*) FROM customer_playlists p WHERE p.customer_id=c.id) playlists,
                (SELECT COUNT(*) FROM devices d WHERE d.customer_id=c.id AND d.last_sync_status='error') errors
                FROM customers c LEFT JOIN resellers r ON r.id=c.reseller_id WHERE {where}
                ORDER BY c.name COLLATE NOCASE,c.id LIMIT ? OFFSET ?""", (*params, PER_PAGE, (page - 1) * PER_PAGE))]
            resellers = con.execute("SELECT id,name FROM resellers ORDER BY name COLLATE NOCASE").fetchall() if role == "admin" else []
            limit = con.execute("SELECT customer_limit FROM resellers WHERE id=?", (reseller,)).fetchone()[0] if reseller else 0
            used = _usage(con, reseller)[0] if reseller else 0
        cases = open_cases("customer", [r["id"] for r in rows], reseller)
        for r in rows:
            r["cases"] = cases.get(r["id"], 0)
        return render_template("cc/customers.html", role=role, rows=rows, total=total, page=page, pages=max(1, -(-total // PER_PAGE)),
                               q=term, owner=owner, resellers=resellers, act=act(role), limit=limit, used=used)

    def customer(role, customer_id):
        reseller, denied = guard(role)
        if denied:
            return denied
        scope, params = own(role, reseller)
        with db() as con:
            rows = _dashboard_rows(con, "AND c.id=? " + scope, (customer_id, *params))[0]
            if not rows:
                abort(404)
            resellers = con.execute("SELECT id,name,enabled FROM resellers ORDER BY name COLLATE NOCASE").fetchall() if role == "admin" else []
        support._fresh()
        with store.tx() as c:
            extra, p = ("AND reseller=?", (customer_id, reseller)) if reseller is not None else ("", (customer_id,))
            cases = [dict(r) for r in c.execute(f"SELECT id,issue,status,updated,level FROM cc_cases WHERE customer=? {extra} ORDER BY updated DESC LIMIT 10", p)]
        return render_template("cc/customer.html", role=role, customer=rows[0], resellers=resellers, cases=cases, act=act(role))

    # ---------- Geräte ----------
    def devices(role):
        reseller, denied = guard(role)
        if denied:
            return denied
        chosen = request.args.get("filter", "alle")
        term = request.args.get("q", "").strip()[:80]
        scope, params = own(role, reseller)
        where, params = f"1=1 {scope}", list(params)
        filters = {"alle": ("Alle", ""), "fehler": ("Sync-Fehler", " AND d.last_sync_status='error'"),
                   "wartet": ("Sync ausstehend", " AND COALESCE(d.applied_config_version,0)<>COALESCE(d.config_version,1)")}
        if role == "admin":
            filters["offen"] = ("Ohne Kunden", " AND c.name='" + routing.UNASSIGNED + "'")
            filters["gesperrt"] = ("Gesperrt", " AND d.enabled=0")
        chosen = chosen if chosen in filters else "alle"
        where += filters[chosen][1]
        if term:
            like = "%" + term.casefold().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where += " AND (epi_casefold(d.display_name) LIKE ? ESCAPE '\\' OR epi_casefold(d.device_id) LIKE ? ESCAPE '\\' OR epi_casefold(c.name) LIKE ? ESCAPE '\\')"
            params += [like] * 3
        page = page_number()
        with db() as con:
            total = con.execute(f"SELECT COUNT(*) FROM devices d JOIN customers c ON c.id=d.customer_id WHERE {where}", params).fetchone()[0]
            rows = [dict(r) for r in con.execute(f"""SELECT d.id,d.display_name,d.device_id,d.platform,d.enabled,d.last_sync_status,d.config_version,
                d.applied_config_version,c.id customer_id,c.name customer_name FROM devices d JOIN customers c ON c.id=d.customer_id WHERE {where}
                ORDER BY c.name COLLATE NOCASE,d.display_name COLLATE NOCASE,d.id LIMIT ? OFFSET ?""", (*params, PER_PAGE, (page - 1) * PER_PAGE))]
            choices = con.execute(f"SELECT c.id,c.name FROM customers c WHERE c.name<>? {scope} ORDER BY c.name COLLATE NOCASE",
                                  (routing.UNASSIGNED, *own(role, reseller)[1])).fetchall()
        cases = open_cases("device", [r["id"] for r in rows], reseller)
        with store.tx() as c:
            versions = {r["device"]: r for r in c.execute("SELECT device,customer,version,build,checked FROM device_state")} if rows else {}
        for r in rows:
            r["cases"] = cases.get(r["id"], 0)
            state = versions.get(r["id"])
            r["state"] = state if state and state["customer"] == r["customer_id"] else None
            r["unassigned"] = r["customer_name"] == routing.UNASSIGNED
        return render_template("cc/devices.html", role=role, rows=rows, total=total, page=page, pages=max(1, -(-total // PER_PAGE)), q=term,
                               chosen=chosen, filters=filters, customers=choices, act=act(role))

    def device(role, device_id):
        reseller, denied = guard(role)
        if denied:
            return denied
        scope, params = own(role, reseller)
        with db() as con:
            row = con.execute(f"""SELECT d.*,c.name customer_name,c.reseller_id,r.name reseller_name FROM devices d JOIN customers c ON c.id=d.customer_id
                LEFT JOIN resellers r ON r.id=c.reseller_id WHERE d.id=? {scope}""", (device_id, *params)).fetchone()
            if row is None or (role == "reseller" and row["customer_name"] == routing.UNASSIGNED):
                abort(404)
            item = {k: row[k] for k in row.keys() if k != "session_token_hash"}
            item["unassigned"] = row["customer_name"] == routing.UNASSIGNED
            licence = con.execute("""SELECT s.id subject_id,s.trial_expires_at,l.id license_id,l.source,l.reseller_id seller,l.activated_at,x.name seller_name
                FROM license_subjects s LEFT JOIN lifetime_licenses l ON l.subject_id=s.id AND l.status='ACTIVE' LEFT JOIN resellers x ON x.id=l.reseller_id
                WHERE s.current_device_id=? ORDER BY l.id DESC,s.id DESC LIMIT 1""", (row["device_id"],)).fetchone()
            report = con.execute("SELECT * FROM update_reports WHERE device_id=?", (device_id,)).fetchone()
            targets = con.execute("SELECT id,name FROM customers WHERE name<>? ORDER BY name COLLATE NOCASE", (routing.UNASSIGNED,)).fetchall() if role == "admin" else []
        support.sync(device_id)
        with store.tx() as c:
            extra, p = ("AND reseller=?", (device_id, reseller)) if reseller is not None else ("AND customer=?", (device_id, row["customer_id"]))
            cases = [dict(r) for r in c.execute(f"SELECT id,issue,status,updated,level FROM cc_cases WHERE device=? {extra} ORDER BY updated DESC LIMIT 10", p)]
            state = c.execute("SELECT * FROM device_state WHERE device=? AND customer=?", (device_id, row["customer_id"])).fetchone()
            remote = store._remote_allowed(c, device_id, row["customer_id"])
        extra = dashboard_context(app) if role == "admin" else {}
        return render_template("cc/device.html", **{**extra, **dict(role=role, device=item, licence=licence, report=report, cases=cases, state=state,
                               remote=remote, targets=targets, act=act(role), route=support.route(device_id) if role == "admin" else None)})

    # ---------- Reseller (nur Admin) ----------
    def resellers():
        _, denied = guard("admin")
        if denied:
            return denied
        with db() as con:
            rows = [dict(r) for r in con.execute("""SELECT r.id,r.name,r.username,r.enabled,r.branding_name,r.customer_limit,r.device_limit,
                (SELECT COUNT(*) FROM customers c WHERE c.reseller_id=r.id) customers,
                (SELECT COUNT(*) FROM devices d JOIN customers c ON c.id=d.customer_id WHERE c.reseller_id=r.id) devices,
                (SELECT COALESCE(SUM(amount),0) FROM credit_transactions t WHERE t.reseller_id=r.id) credits
                FROM resellers r ORDER BY r.enabled DESC,r.name COLLATE NOCASE""")]
        support._fresh()
        with store.tx() as c:
            open_ = dict(c.execute(f"SELECT reseller,COUNT(*) FROM cc_cases WHERE status IN {OPEN_SQL} AND level=1 GROUP BY reseller").fetchall())
        for r in rows:
            r["cases"] = open_.get(r["id"], 0)
        return render_template("cc/resellers.html", role="admin", rows=rows, standard=support.permission(0), own=support.individual_permissions(), portal=f"https://{RESELLER_PUBLIC_HOST}")

    def reseller_detail(reseller_id):
        _, denied = guard("admin")
        if denied:
            return denied
        with db() as con:
            row = con.execute("SELECT id,name,username,enabled,branding_name,customer_limit,device_limit,created_at FROM resellers WHERE id=?", (reseller_id,)).fetchone()
            if row is None:
                abort(404)
            customers_, devices_ = _usage(con, reseller_id)
            credits = con.execute("SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE reseller_id=?", (reseller_id,)).fetchone()[0]
        support._fresh()
        with store.tx() as c:
            tally = dict(c.execute("SELECT CASE WHEN status='resolved' THEN 'resolved' WHEN level=2 THEN 'escalated' ELSE 'open' END s,COUNT(*) FROM cc_cases WHERE reseller=? GROUP BY s", (reseller_id,)).fetchall())
        return render_template("cc/reseller.html", role="admin", reseller=row, customers=customers_, devices=devices_, credits=credits,
                               tally=tally, permission=support.permission(reseller_id), standard=support.permission(0))

    # ---------- System ----------
    def system():
        _, denied = guard("admin")
        if denied:
            return denied
        with db() as con:
            audit = [dict(r) for r in con.execute("SELECT actor_type,actor_id,action,entity_type,entity_id,created_at FROM audit_log ORDER BY id DESC LIMIT 40")]
        with store.tx() as c:
            flags = {r[0]: bool(r[1]) for r in c.execute("SELECT name,enabled FROM flags")}
            care = [dict(r) for r in c.execute("SELECT created,action,target FROM audit ORDER BY id DESC LIMIT 40")]
        extra = dashboard_context(app)
        return render_template("cc/system.html", **{**extra, **dict(role="admin", audit=audit, care=care, flags=flags,
                               templates=app.extensions["control_center_templates"], question_build=support.question_build)})

    classic = {"admin": app.view_functions["dashboard"], "reseller": app.view_functions["v080_reseller_dashboard"]}
    app.view_functions["dashboard"] = lambda: home("admin")
    app.view_functions["v080_reseller_dashboard"] = lambda: home("reseller")
    add = app.add_url_rule
    for role in ("admin", "reseller"):
        add(f"/{role}/kunden", f"cc_{role}_customers", lambda role=role: customers(role))
        add(f"/{role}/kunden/<int:customer_id>", f"cc_{role}_customer", lambda customer_id, role=role: customer(role, customer_id))
        add(f"/{role}/geraete", f"cc_{role}_devices", lambda role=role: devices(role))
        add(f"/{role}/geraete/<int:device_id>", f"cc_{role}_device", lambda device_id, role=role: device(role, device_id))
    add("/admin/reseller", "cc_admin_resellers", resellers)
    add("/admin/reseller/<int:reseller_id>", "cc_admin_reseller", reseller_detail)
    add("/admin/system", "cc_admin_system", system)

    @app.get("/admin/klassisch")
    def cc_classic():
        """Frühere Gesamtansicht als Rückfallebene."""
        path, rule = request.path, request.url_rule
        denied = web_auth()
        if denied:
            return denied
        from types import SimpleNamespace
        try:
            request.path, request.url_rule = "/admin", SimpleNamespace(endpoint="dashboard")
            return classic["admin"]()
        finally:
            request.path, request.url_rule = path, rule
