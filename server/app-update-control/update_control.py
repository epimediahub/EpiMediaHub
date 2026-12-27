"""Authenticated, opt-in Android update campaigns. No APK URLs or signing keys."""
import hashlib
import hmac
import re
import secrets
import time

VERSION = re.compile(r"[0-9]{1,6}(\.[0-9]{1,6}){2,3}\Z")
ANDROID_PLATFORMS = ("android", "androidtv", "android_tv", "firetv", "fire_tv", "android-mobile")
CSRF = "_epi_update_csrf"
LEASE = 45
MAX_SECONDS = 72 * 3600
MODES = {"optional", "required", "off"}
STATES = {"checked", "offered", "installer_opened", "failed", "deferred"}


def migrate(con):
    con.execute("""CREATE TABLE IF NOT EXISTS update_campaigns (
        scope TEXT NOT NULL, scope_id INTEGER NOT NULL, mode TEXT NOT NULL,
        target_build INTEGER NOT NULL, expires INTEGER NOT NULL, generation TEXT NOT NULL,
        PRIMARY KEY(scope,scope_id))""")
    con.execute("""CREATE TABLE IF NOT EXISTS update_reports (
        device_id INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
        build INTEGER NOT NULL, version TEXT NOT NULL, checked_at INTEGER NOT NULL,
        status TEXT NOT NULL, generation TEXT NOT NULL DEFAULT '')""")
    con.execute("""CREATE TABLE IF NOT EXISTS update_audit (
        id INTEGER PRIMARY KEY, created_at INTEGER NOT NULL, action TEXT NOT NULL,
        scope TEXT NOT NULL, scope_id INTEGER NOT NULL, mode TEXT NOT NULL,
        target_build INTEGER NOT NULL, generation TEXT NOT NULL)""")


def integer(value, minimum=1, maximum=2147483647):
    if type(value) is int:
        result = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        result = int(value)
    else:
        raise ValueError("Ungültige Zahl")
    if not minimum <= result <= maximum:
        raise ValueError("Zahl außerhalb des Bereichs")
    return result


def campaign(con, scope, ids, mode, target, hours, now, confirmed=False):
    if scope not in {"global", "customer", "device"} or mode not in MODES:
        raise ValueError("Ungültige Auswahl")
    hours = integer(hours, 1, 72)
    target = 0 if mode == "off" else integer(target)
    if mode == "required" and not confirmed:
        raise ValueError("Pflichtupdate muss ausdrücklich bestätigt werden")
    if scope == "global":
        if ids:
            raise ValueError("Globale Auswahl darf keine Geräte-IDs enthalten")
        ids = [0]
    else:
        ids = sorted(set(integer(i) for i in ids))
        if not ids or len(ids) > 500:
            raise ValueError("Bitte 1 bis 500 Ziele auswählen")
        table = "customers" if scope == "customer" else "devices"
        for item in ids:
            if not con.execute(f"SELECT 1 FROM {table} WHERE id=? AND enabled=1", (item,)).fetchone():
                raise ValueError("Ziel nicht gefunden oder deaktiviert")
    generation = secrets.token_hex(16)
    for item in ids:
        con.execute("""INSERT INTO update_campaigns VALUES(?,?,?,?,?,?)
            ON CONFLICT(scope,scope_id) DO UPDATE SET mode=excluded.mode,
            target_build=excluded.target_build, expires=excluded.expires,
            generation=excluded.generation""", (scope,item,mode,target,now+hours*3600,generation))
        con.execute("INSERT INTO update_audit(created_at,action,scope,scope_id,mode,target_build,generation) VALUES(?,?,?,?,?,?,?)",
                    (now,"set",scope,item,mode,target,generation))
    return generation


def stop_all(con, now):
    con.execute("DELETE FROM update_campaigns")
    con.execute("INSERT INTO update_audit(created_at,action,scope,scope_id,mode,target_build,generation) VALUES(?,?,?,?,?,?,?)",
                (now,"stop_all","global",0,"off",0,secrets.token_hex(16)))


def effective(con, device_id, customer_id, installed, now):
    # A specific policy (including 'off' or an already satisfied one) overrides
    # broader campaigns. Expired policies never grant a mandatory lease.
    row = con.execute("""SELECT mode,target_build,expires,generation FROM update_campaigns
        WHERE expires>? AND ((scope='device' AND scope_id=?) OR
        (scope='customer' AND scope_id=?) OR (scope='global' AND scope_id=0))
        ORDER BY CASE scope WHEN 'device' THEN 0 WHEN 'customer' THEN 1 ELSE 2 END LIMIT 1""",
        (now,device_id,customer_id)).fetchone()
    if not row or row[0] == "off" or installed >= row[1]:
        return {"mode":"off"}
    return {"mode":row[0],"target_build":row[1],"lease_seconds":min(LEASE,row[2]-now),"generation":row[3]}


def authenticate(con, authorization):
    if not isinstance(authorization,str) or not authorization.startswith("Bearer "):
        return None
    token = authorization[7:].strip()
    if not 16 <= len(token) <= 512:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    return con.execute("""SELECT d.id,d.customer_id,d.platform FROM devices d
        JOIN customers c ON c.id=d.customer_id WHERE d.session_token_hash=?
        AND d.enabled=1 AND c.enabled=1""", (digest,)).fetchone()


def report(con, device_id, build, version, status, generation, now):
    con.execute("""INSERT INTO update_reports(device_id,build,version,checked_at,status,generation)
        VALUES(?,?,?,?,?,?) ON CONFLICT(device_id) DO UPDATE SET build=excluded.build,
        version=excluded.version,checked_at=excluded.checked_at,status=excluded.status,
        generation=excluded.generation""",(device_id,build,version,now,status,generation))


def install(app, db):
    """Call from provisioning wsgi after normal dashboard/CSRF registration."""
    from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
    if app.extensions.get("epimediahub_update_control"):
        return
    with db() as con:
        # Refuse incompatible deployments before adding routes.
        con.execute("SELECT id,customer_id,device_id,platform,session_token_hash,enabled FROM devices LIMIT 0")
        con.execute("SELECT id,name,enabled FROM customers LIMIT 0")
        migrate(con)
    app.extensions["epimediahub_update_control"] = True

    def admin():
        if not session.get("admin"):
            abort(403)

    def verify_csrf():
        token = session.get(CSRF, "")
        supplied = request.form.get(CSRF, "")
        if not isinstance(token,str) or not isinstance(supplied,str) or len(token)<32 or not hmac.compare_digest(token,supplied):
            abort(403)

    @app.after_request
    def update_control_headers(response):
        if request.path.startswith("/admin/app-updates") or request.path == "/v1/device/app-update":
            response.headers["Cache-Control"] = "no-store, private"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/admin/app-updates")
    def epi_update_dashboard():
        admin()
        if not session.get(CSRF):
            session[CSRF] = secrets.token_urlsafe(32)
        now = int(time.time())
        with db() as con:
            columns = {r[1] for r in con.execute("PRAGMA table_info(devices)")}
            label = "COALESCE(NULLIF(d.display_name,''),d.device_id)" if "display_name" in columns else "d.device_id"
            rows = con.execute(f"""SELECT d.id,{label} AS label,d.platform,c.name customer,c.id customer_id,
                r.build,r.version,r.checked_at,r.status FROM devices d JOIN customers c ON c.id=d.customer_id
                LEFT JOIN update_reports r ON r.device_id=d.id WHERE d.enabled=1 AND c.enabled=1
                ORDER BY c.name,d.id""").fetchall()
            devices = []
            for row in rows:
                if row[2].lower() not in ANDROID_PLATFORMS:
                    continue
                grant = effective(con,row[0],row[4],row[5] or 0,now)
                devices.append(dict(id=row[0],label=row[1],platform=row[2],customer=row[3],
                    build=row[5],version=row[6],checked=row[7],status=row[8],grant=grant))
            customers = con.execute("SELECT id,name FROM customers WHERE enabled=1 ORDER BY name,id").fetchall()
            policies = con.execute("SELECT scope,scope_id,mode,target_build,expires FROM update_campaigns WHERE expires>? ORDER BY scope,scope_id",(now,)).fetchall()
            audit = con.execute("SELECT created_at,action,scope,scope_id,mode,target_build FROM update_audit ORDER BY id DESC LIMIT 20").fetchall()
        def timestamp(n):
            return time.strftime("%Y-%m-%d %H:%M UTC",time.gmtime(n)) if n else "–"
        return render_template("app_update_control.html",devices=devices,customers=customers,policies=policies,
          audit=audit,csrf=session[CSRF],timestamp=timestamp)

    @app.post("/admin/app-updates")
    def epi_update_set():
        admin()
        verify_csrf()
        try:
            now=int(time.time())
            with db() as con:
                if request.form.get("action") == "stop_all":
                    stop_all(con,now)
                elif request.form.get("action") == "set":
                    scope = request.form.get("scope")
                    ids = request.form.getlist("device_ids" if scope=="device" else "customer_ids") if scope!="global" else []
                    campaign(con,scope,ids,request.form.get("mode"),request.form.get("target_build"),
                        request.form.get("hours"),now,request.form.get("confirm")=="PFLICHTUPDATE")
                else:
                    raise ValueError("Unbekannte Aktion")
            flash("Update-Verwaltung gespeichert.","success")
        except ValueError as exc:
            flash(str(exc),"error")
        return redirect(url_for("epi_update_dashboard"),code=303)

    @app.post("/v1/device/app-update")
    def epi_update_device():
        if request.content_length is None or request.content_length > 4096:
            return jsonify(error="invalid_request"),400
        body=request.get_json(silent=True)
        if not isinstance(body,dict):
            return jsonify(error="invalid_request"),400
        try:
            build=integer(body.get("build"))
            version=body.get("version")
            status=body.get("status","checked")
            generation=body.get("generation","")
            if not isinstance(version,str) or not VERSION.fullmatch(version) or not isinstance(status,str) or status not in STATES:
                raise ValueError()
            if not isinstance(generation,str) or not re.fullmatch(r"(?:[a-f0-9]{32})?",generation):
                raise ValueError()
        except ValueError:
            return jsonify(error="invalid_request"),400
        with db() as con:
            row=authenticate(con,request.headers.get("Authorization",""))
            if not row:
                return jsonify(error="device_not_authorized"),401
            if row[2].lower() not in ANDROID_PLATFORMS:
                return jsonify(mode="off")
            now=int(time.time())
            grant=effective(con,row[0],row[1],build,now)
            # Ignore a stale status for a superseded campaign, and never trust
            # any caller-supplied device ID or version as proof of installation.
            if status!="checked" and generation!=grant.get("generation"):
                status,generation="checked",""
            if status == "checked":
                generation = grant.get("generation","")
                previous = con.execute("SELECT build,status,generation FROM update_reports WHERE device_id=?", (row[0],)).fetchone()
                if previous and previous[0] == build and previous[2] == generation:
                    status = previous[1]
            report(con,row[0],build,version,status,generation,now)
            return jsonify(**grant)
