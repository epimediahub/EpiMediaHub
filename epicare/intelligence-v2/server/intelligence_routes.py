"""Install inside the existing authenticated Control Center, no new public route."""
from flask import abort, render_template, request, session, redirect, flash
import hmac
import secrets
from .intelligence import Intelligence, POLICY_KEYS

CSRF = "_epicare_intelligence_csrf"

def install_intelligence(app, db, store, support):
    from app import web_auth
    from dashboard_v080 import _reseller_guard
    intelligence = Intelligence(store, db, support)
    app.extensions["epicare_intelligence"] = intelligence

    def dashboard(role):
        if role=="admin":
            denied=web_auth()
            reseller=None
        else:
            row,denied=_reseller_guard(db)
            reseller=int(row["id"]) if row else None
        if denied: return denied
        if role!="admin" and reseller is None: abort(403)
        if role=="admin" and CSRF not in session:
            session[CSRF]=secrets.token_urlsafe(32)
        return render_template("cc/intelligence.html",role=role,csrf=session.get(CSRF,""),**intelligence.view(reseller))

    app.add_url_rule("/admin/epicare-intelligence","admin_epicare_intelligence",lambda:dashboard("admin"))
    app.add_url_rule("/reseller/epicare-intelligence","reseller_epicare_intelligence",lambda:dashboard("reseller"))
    @app.post("/admin/epicare-intelligence")
    def update_intelligence_policy():
        denied=web_auth()
        if denied: return denied
        expected=session.get(CSRF,"")
        if not expected or not hmac.compare_digest(expected,request.form.get("intel_csrf","")):abort(403)
        if request.form.get("confirm")!="yes":abort(400)
        intelligence.set_policy({key:request.form.get("policy_"+key)=="on" for key in POLICY_KEYS})
        flash("EpiCare Intelligence","success")
        return redirect("/admin/epicare-intelligence",code=303)
