"""Flask adapter for the existing verified provisioning application.
Install explicitly after update_control; do not start a separate public server.
"""
from __future__ import annotations
import hmac
import secrets
from store import exact, number, choices, CONFIG, COMMAND_PROFILES, ISSUES
from signatures import audience

CSRF="_epicare_csrf"
ANDROID={"android","androidtv","android_tv","firetv","fire_tv","android-mobile"}

def install(app, db, store, signer, authenticator):
    from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
    if app.extensions.get("epicare_support"):
        return
    if signer is None:
        raise ValueError("EpiCare requires a configured signing key")
    with db() as con:
        con.execute("SELECT id,customer_id,platform,session_token_hash,enabled FROM devices LIMIT 0")
        con.execute("SELECT id,enabled FROM customers LIMIT 0")
    app.extensions["epicare_support"]=True

    @app.after_request
    def headers(response):
        if request.path.startswith("/admin/epicare") or request.path in {"/v1/device/epicare","/epicare/help"}:
            response.headers["Cache-Control"]="no-store, private"
            response.headers["X-Content-Type-Options"]="nosniff"
            response.headers["X-Frame-Options"]="DENY"
            response.headers["Referrer-Policy"]="no-referrer"
        return response

    def admin(write=False):
        if not session.get("admin"): abort(403)
        if write:
            token=session.get(CSRF,"")
            supplied=request.form.get(CSRF,"")
            if type(token) is not str or len(token)<32 or not hmac.compare_digest(token,supplied): abort(403)

    def device_auth():
        auth=request.headers.get("Authorization","")
        with db() as con: row=authenticator(con,auth)
        if not row or str(row[2]).lower() not in ANDROID: return None
        return int(row[0]),int(row[1]),audience(auth[7:].strip())

    @app.post("/v1/device/epicare")
    def epicare_device():
        # Read only bounded JSON, never accept credentials in request body.
        identity=device_auth()
        if identity is None: return jsonify(error="device_not_authorized"),401
        if request.content_length is None or request.content_length>16384:
            return jsonify(error="invalid_request"),400
        data=request.get_json(silent=True)
        device,customer,aud=identity
        try:
            exact(data,{"action","payload"})
            action=choices(data["action"],{"hello","poll","claim","complete","report","reports","consent","event","remote_permission","config_ack","helper_code","helper_revoke"})
            p=data["payload"]
            if action=="hello":
                snapshot=store.enroll(device,customer,p,aud)
                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot))
            if action=="poll":
                exact(p,())
                snapshot=store.snapshot(device,customer,aud)
                commands=store.pending(device,customer,aud)
                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot),
                               commands=signer.sign("commands",aud,store.clock(),commands))
            if action=="claim":
                exact(p,{"id"})
                result=store.claim(device,customer,p["id"],aud)
                ttl=min(30,result["expires"]-store.clock())
                if ttl<=0: return jsonify(error="expired"),409
                return jsonify(envelope=signer.sign("claim",aud,store.clock(),result,ttl))
            if action=="complete":
                exact(p,{"id","result"},{"diagnostic"})
                store.complete(device,customer,p["id"],p["result"],aud,p.get("diagnostic"))
                return jsonify(ok=True)
            if action=="remote_permission":
                exact(p,{"enabled"})
                return jsonify(store.permission(device,customer,p["enabled"],aud))
            if action=="config_ack":
                return jsonify(store.config_ack(device,customer,p,aud))
            if action=="helper_code":
                exact(p,{"confirmed"})
                return jsonify(store.issue_helper(device,customer,aud,p["confirmed"]))
            if action=="helper_revoke":
                exact(p,())
                return jsonify(store.revoke_helper(device,customer))
            if action=="report":
                return jsonify(store.submit_report(device,customer,p))
            if action=="reports":
                exact(p,())
                return jsonify(reports=store.reports(device,customer))
            if action=="consent":
                exact(p,{"enabled"})
                store.consent(device,customer,p["enabled"],aud)
                return jsonify(ok=True)
            if action=="event":
                store.event(device,customer,p,aud)
                return jsonify(ok=True)
        except (ValueError,TypeError):
            return jsonify(error="invalid_or_unavailable"),400

    @app.get("/epicare/help")
    def epicare_help():
        if not session.get("_epicare_help_csrf"):session["_epicare_help_csrf"]=secrets.token_urlsafe(32)
        return render_template("epicare_help.html",csrf=session["_epicare_help_csrf"],issues=sorted(ISSUES),status=None)
    @app.post("/epicare/help")
    def epicare_help_submit():
        if request.content_length is None or request.content_length>4096:abort(400)
        csrf=session.get("_epicare_help_csrf","")
        if not csrf or not hmac.compare_digest(csrf,request.form.get("_epicare_help_csrf","")):abort(403)
        status="invalid"
        try:
            code=request.form.get("code","")
            issue=request.form.get("issue","")
            if request.form.get("confirm")!="yes":raise ValueError("confirmation missing")
            scope=store.helper_scope(code)
            # Match the existing live provisioning session hash, not a supplied device ID.
            with db() as con:
                row=con.execute("""SELECT 1 FROM devices d JOIN customers c ON c.id=d.customer_id
                    WHERE d.id=? AND d.customer_id=? AND d.session_token_hash=? AND d.enabled=1 AND c.enabled=1""",scope).fetchone()
            if not row:raise ValueError("expired device")
            store.use_helper(code,scope,issue,True)
            status="sent"
        except (ValueError,TypeError):
            pass
        session["_epicare_help_csrf"]=secrets.token_urlsafe(32)
        return render_template("epicare_help.html",csrf=session["_epicare_help_csrf"],issues=sorted(ISSUES),status=status),200 if status=="sent" else 400

    @app.get("/admin/epicare")
    def epicare_dashboard():
        admin()
        if not session.get(CSRF): session[CSRF]=secrets.token_urlsafe(32)
        with store.tx() as c:
            devices=[dict(r) for r in c.execute("""SELECT d.device,d.platform,d.build,d.version,d.checked,d.consent,
                   COALESCE(p.allowed,0) remote_allowed,a.revision ack_revision,a.status ack_status,a.applied ack_keys
                   FROM device_state d LEFT JOIN remote_permissions p ON p.device=d.device
                   LEFT JOIN config_ack a ON a.device=d.device ORDER BY d.checked DESC LIMIT 200""")]
            revision=c.execute("SELECT v FROM meta WHERE k='revision'").fetchone()[0]
            configurations=[dict(r) for r in c.execute("SELECT scope,scope_id,revision,payload FROM configs ORDER BY scope,scope_id LIMIT 200")]
            history=[dict(r) for r in c.execute("SELECT scope,scope_id,revision,created FROM config_history ORDER BY revision DESC LIMIT 50")]
            flags={r[0]:bool(r[1]) for r in c.execute("SELECT name,enabled FROM flags")}
            recent=[dict(r) for r in c.execute("""SELECT c.id,c.device,c.action,c.status,c.created,c.expires,r.diag
                       FROM commands c LEFT JOIN command_results r ON r.id=c.id ORDER BY c.created DESC LIMIT 50""")]
        return render_template("epicare_dashboard.html",devices=devices,flags=flags,recent=recent,
                               daily=store.summary(1),weekly=store.summary(7),csrf=session[CSRF],
                               revision=revision,configurations=configurations,history=history,alerts=store.alerts())

    @app.get("/admin/epicare/alerts")
    def epicare_alerts():
        admin()
        return jsonify(store.alerts())

    def active_device(device):
        with db() as con:
            row=con.execute("""SELECT 1 FROM devices d JOIN customers c ON c.id=d.customer_id
                       WHERE d.id=? AND d.enabled=1 AND c.enabled=1""",(device,)).fetchone()
        if not row: raise ValueError("inactive device")

    @app.post("/admin/epicare")
    def epicare_admin_action():
        admin(write=True)
        f=request.form
        try:
            action=f.get("action")
            if action=="flag":
                if f.get("confirm")!="BESTÄTIGEN": raise ValueError("confirmation missing")
                enabled=choices(f.get("enabled"),{"on","off"})=="on"
                store.set_flag(f.get("flag"),enabled)
            elif action=="command":
                if f.get("confirm")!="BESTÄTIGEN": raise ValueError("confirmation missing")
                device=number(int(f.get("device","0")))
                active_device(device)
                cmd=f.get("command")
                values={"profile":f.get("profile")} if cmd=="set_player_profile" else {}
                store.enqueue(device,cmd,values)
            elif action in {"config","rollback"}:
                if f.get("confirm")!="BESTÄTIGEN": raise ValueError("confirmation missing")
                scope=choices(f.get("scope"),{"global","customer","device"})
                scope_id=number(int(f.get("scope_id","0")),0)
                if scope=="device": active_device(scope_id)
                if scope=="customer":
                    with db() as con:
                        if not con.execute("SELECT 1 FROM customers WHERE id=? AND enabled=1",(scope_id,)).fetchone(): raise ValueError("inactive customer")
                if action=="rollback":
                    store.rollback_config(scope,scope_id,number(int(f.get("revision","0"))),confirmed=True)
                else:
                    values={}
                    for key,kind in CONFIG.items():
                        value=f.get(key,"inherit")
                        if value=="inherit": continue
                        values[key]=choices(value,COMMAND_PROFILES) if kind is str else choices(value,{"on","off"})=="on"
                    store.set_config(scope,scope_id,values,confirmed=True)
            elif action=="ack_alert":
                store.acknowledge_alert(number(int(f.get("alert_id","0"))))
            elif action=="resolve":
                store.resolve(f.get("incident",""),f.get("status",""))
            else: raise ValueError("unsupported action")
            flash("EpiCare: Auftrag gespeichert.","success")
        except (ValueError,TypeError):
            flash("EpiCare: Auftrag nicht angenommen. Auswahl und Berechtigung prüfen.","error")
        return redirect(url_for("epicare_dashboard"),code=303)
