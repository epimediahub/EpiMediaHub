"""Flask adapter for the existing verified provisioning application.
Install explicitly after update_control; do not start a separate public server.
"""
from __future__ import annotations
import hmac
import secrets
from store import exact, number, choices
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
        if request.path.startswith("/admin/epicare") or request.path=="/v1/device/epicare":
            response.headers["Cache-Control"]="no-store, private"
            response.headers["X-Content-Type-Options"]="nosniff"
            response.headers["X-Frame-Options"]="DENY"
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
            action=choices(data["action"],{"hello","poll","claim","complete","report","reports","consent","event"})
            p=data["payload"]
            if action=="hello":
                snapshot=store.enroll(device,customer,p)
                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot))
            if action=="poll":
                exact(p,())
                snapshot=store.snapshot(device,customer)
                commands=store.pending(device,customer)
                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot),
                               commands=signer.sign("commands",aud,store.clock(),commands))
            if action=="claim":
                exact(p,{"id"})
                result=store.claim(device,customer,p["id"])
                ttl=min(30,result["expires"]-store.clock())
                if ttl<=0: return jsonify(error="expired"),409
                return jsonify(envelope=signer.sign("claim",aud,store.clock(),result,ttl))
            if action=="complete":
                exact(p,{"id","result"})
                store.complete(device,customer,p["id"],p["result"])
                return jsonify(ok=True)
            if action=="report":
                return jsonify(store.submit_report(device,customer,p))
            if action=="reports":
                exact(p,())
                return jsonify(reports=store.reports(device,customer))
            if action=="consent":
                exact(p,{"enabled"})
                store.consent(device,customer,p["enabled"])
                return jsonify(ok=True)
            if action=="event":
                store.event(device,customer,p)
                return jsonify(ok=True)
        except (ValueError,TypeError):
            return jsonify(error="invalid_or_unavailable"),400

    @app.get("/admin/epicare")
    def epicare_dashboard():
        admin()
        if not session.get(CSRF): session[CSRF]=secrets.token_urlsafe(32)
        with store.tx() as c:
            devices=[dict(r) for r in c.execute("SELECT device,platform,build,version,checked,consent FROM device_state ORDER BY checked DESC LIMIT 200")]
            flags={r[0]:bool(r[1]) for r in c.execute("SELECT name,enabled FROM flags")}
            recent=[dict(r) for r in c.execute("SELECT id,device,action,status,created,expires FROM commands ORDER BY created DESC LIMIT 50")]
        return render_template("epicare_dashboard.html",devices=devices,flags=flags,recent=recent,
                               daily=store.summary(1),weekly=store.summary(7),csrf=session[CSRF])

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
            elif action=="resolve":
                store.resolve(f.get("incident",""),f.get("status",""))
            else: raise ValueError("unsupported action")
            flash("EpiCare: Auftrag gespeichert.","success")
        except (ValueError,TypeError):
            flash("EpiCare: Auftrag nicht angenommen. Auswahl und Berechtigung prüfen.","error")
        return redirect(url_for("epicare_dashboard"),code=303)
