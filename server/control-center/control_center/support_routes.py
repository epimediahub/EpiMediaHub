"""Support-Routen für Admin und Reseller sowie der Gerätezugang für Status und Rückfragen."""
from __future__ import annotations

from flask import abort, flash, jsonify, redirect, render_template, request, session

from . import catalog as K
from .pages import ACTIONS  # noqa: F401  (gemeinsame Aktionsnamen)
from .support_store import NotFound, Refused

VIEWS = {
    "admin": [("todo", "Zu erledigen"), ("waiting", "Wartet"), ("reseller", "Beim Reseller"), ("resolved", "Gelöst")],
    "reseller": [("todo", "Zu erledigen"), ("waiting", "Wartet"), ("escalated", "Beim Admin"), ("resolved", "Gelöst")],
}


def install_support(app, db, support, authenticate, campaign):
    from dashboard_v080 import _reseller_guard
    from app import web_auth
    decorate = app.extensions["control_center_decorate"]

    def who(role):
        if role == "admin":
            denied = web_auth()
            return None, denied
        row, denied = _reseller_guard(db)
        return (int(row["id"]) if row else None), denied

    def inbox(role):
        reseller, denied = who(role)
        if denied:
            return denied
        view = request.args.get("ansicht", "todo")
        view = view if view in dict(VIEWS[role]) else "todo"
        rows = decorate(support.queue(reseller, view), reseller)
        term = request.args.get("q", "").strip().casefold()[:80]
        issue = request.args.get("problem", "")
        if issue in K.ISSUES:
            rows = [r for r in rows if r["issue"] == issue]
        if term:
            rows = [r for r in rows if term in f"{r['customer_name']} {r['device_name']} {r['id'][:8]} {r['reseller_name'] or ''} {r.get('context',{}).get('title','')} {r.get('context',{}).get('playlist','')}".casefold()]
        return render_template("cc/inbox.html", role=role, view=view, views=VIEWS[role], rows=rows, counts=support.counts(reseller), q=term, issue=issue, quiet=support.alerts(reseller))

    def case(role, case_id):
        reseller, denied = who(role)
        if denied:
            return denied
        try:
            item = support.detail(case_id, reseller)
        except NotFound:
            abort(404)
        decorate([item], reseller)
        owner = None
        if role == "admin" and item["route"].owner:
            with db() as con:
                row = con.execute("SELECT id,name FROM resellers WHERE id=?", (item["route"].owner,)).fetchone()
                owner = dict(row) if row else None
        steps, suggested, questions = K.GUIDES.get(item["issue"], K.GUIDES["other"])
        return render_template("cc/case.html", role=role, case=item, owner=owner, steps=steps, suggested=suggested, questions=questions)

    def change(role, case_id):
        reseller, denied = who(role)
        if denied:
            return denied
        f = request.form
        action = f.get("aktion", "")
        target = f"/{role}/support/{case_id}"
        try:
            if action == "command":
                if f.get("confirm") != "ja":
                    raise Refused("Bitte die Wartung bestätigen.")
                name = f.get("command", "")
                if name not in K.COMMANDS or (role == "reseller" and name not in K.DELEGABLE):
                    raise Refused("Unbekannte Aktion.")
                support.command(case_id, name, reseller, {"profile": f.get("profile", "")} if name == "set_player_profile" else {})
                flash("Auftrag angelegt. Das Gerät holt ihn beim nächsten Kontakt im Leerlauf ab.", "success")
            elif action == "update" and role == "reseller":
                support.offer_update(case_id, reseller, campaign)
                flash("Update empfohlen. Der Kunde bestätigt die Installation am Gerät.", "success")
            elif action == "confirm_route" and role == "admin":
                support.confirm_route(case_id)
                flash("Zuständigkeit bestätigt. Der Reseller sieht den Fall jetzt.", "success")
            else:
                support.act(case_id, int(f.get("version", "0")), action, reseller, question=f.get("question"), solution=f.get("solution"),
                            reason=f.get("reason"), repeatable=f.get("repeatable"), wish=f.get("wish"), note=f.get("note"), shared=f.get("shared") == "ja")
                flash({"escalate": "An den Admin übergeben. Du siehst den Fall weiter unter „Beim Admin“.", "resolve": "Fall gelöst. Der Kunde sieht den Status in der App.",
                       "return": "Fall an den Reseller zurückgegeben."}.get(action, "Gespeichert."), "success")
        except Refused as exc:
            flash(str(exc), "error")
        except (ValueError, TypeError):
            flash("Die Eingabe war ungültig.", "error")
        except NotFound:
            abort(404)
        return redirect(target, code=303)

    def alerts(role):
        reseller, denied = who(role)
        if denied:
            return jsonify(error="login"), 401
        return jsonify(support.alerts(reseller))

    def quiet(role):
        reseller, denied = who(role)
        if denied:
            return denied
        try:
            support.set_quiet(reseller, int(request.form.get("von", "")), int(request.form.get("bis", "")))
            flash("Ruhezeit gespeichert.", "success")
        except (Refused, ValueError):
            flash("Bitte Stunden von 0 bis 23 wählen.", "error")
        return redirect(f"/{role}/support", code=303)

    for role in ("admin", "reseller"):
        base = f"/{role}/support"
        app.add_url_rule(base, f"cc_{role}_support", lambda role=role: inbox(role))
        app.add_url_rule(f"{base}/hinweise", f"cc_{role}_alerts", lambda role=role: alerts(role))
        app.add_url_rule(f"{base}/ruhezeit", f"cc_{role}_quiet", lambda role=role: quiet(role), methods=["POST"])
        app.add_url_rule(f"{base}/<case_id>", f"cc_{role}_case", lambda case_id, role=role: case(role, case_id))
        app.add_url_rule(f"{base}/<case_id>", f"cc_{role}_case_change", lambda case_id, role=role: change(role, case_id), methods=["POST"])

    @app.get("/admin/support/vorfaelle")
    def cc_incidents():
        _, denied = who("admin")
        return denied or render_template("cc/incidents.html", role="admin", rows=support.incidents(), counts=support.counts(), views=VIEWS["admin"])

    @app.post("/admin/support/vorfaelle/<incident>")
    def cc_incident_change(incident):
        _, denied = who("admin")
        if denied:
            return denied
        try:
            if request.form.get("aktion") == "known":
                support.mark_known(incident, request.form.get("note", ""))
                flash("Hinweis für betroffene Reseller gespeichert.", "success")
            elif request.form.get("aktion") == "resolve" and request.form.get("confirm") == "ja":
                n = support.resolve_incident(incident)
                flash(f"Vorfall gelöst. {n} Fälle wurden abgeschlossen.", "success")
            else:
                flash("Bitte die Aktion bestätigen.", "error")
        except Refused as exc:
            flash(str(exc), "error")
        except NotFound:
            abort(404)
        return redirect("/admin/support/vorfaelle", code=303)

    def save_rights(reseller_id):
        f = request.form
        if reseller_id and f.get("modus") == "standard":
            support.reset_permission(reseller_id)
        else:
            support.set_permission(reseller_id, f.getlist("aktion"), int(f.get("update_build") or 0), replace_all=not reseller_id and f.get("alle") == "ja")
        support.withdraw_updates()

    @app.post("/admin/reseller/standardrechte", defaults={"reseller_id": 0})
    @app.post("/admin/reseller/<int:reseller_id>/rechte")
    def cc_reseller_rights(reseller_id):
        _, denied = who("admin")
        if denied:
            return denied
        try:
            save_rights(reseller_id)
            flash("Rechte gespeichert. Sie gelten sofort.", "success")
        except (Refused, ValueError) as exc:
            flash(str(exc) if isinstance(exc, Refused) else "Ungültige Eingabe.", "error")
        except NotFound:
            abort(404)
        return redirect(f"/admin/reseller/{reseller_id}" if reseller_id else "/admin/reseller", code=303)

    @app.get("/admin/wirkung")
    def cc_impact():
        """Zahl der betroffenen Geräte vor einer Aktion. Nur lesend."""
        _, denied = who("admin")
        if denied:
            return jsonify(error="login"), 401
        scope = request.args.get("scope")
        ids = [int(v) for v in request.args.getlist("id") if v.isdecimal() and len(v) < 10][:500]
        sql = """SELECT COUNT(*) devices,COUNT(DISTINCT d.customer_id) customers FROM devices d JOIN customers c ON c.id=d.customer_id
                 WHERE d.enabled=1 AND c.enabled=1"""
        if scope in ("device", "customer"):
            if not ids:
                return jsonify(devices=0, customers=0)
            sql += f" AND {'d.id' if scope == 'device' else 'c.id'} IN ({','.join('?' for _ in ids)})"
        elif scope != "global":
            abort(400)
        with db() as con:
            row = con.execute(sql, ids if scope != "global" else ()).fetchone()
        return jsonify(devices=row[0], customers=row[1])

    # ---------- Gerät ----------
    def identity():
        with db() as con:
            row = authenticate(con, request.headers.get("Authorization", ""))
        return (int(row[0]), int(row[1])) if row else None

    @app.before_request
    def cc_revalidate_before_delivery():
        """Vor jedem EpiCare-Abruf prüfen, ob Reseller-Aufträge für dieses Gerät noch erlaubt sind."""
        if request.method == "POST" and request.path == "/v1/device/epicare":
            who_ = identity()
            if who_:
                support.revalidate_device(who_[0])
        elif request.method == "POST" and request.path == "/v1/device/app-update":
            who_ = identity()
            if who_:
                support.withdraw_updates(who_[0])

    @app.after_request
    def cc_record_origin(response):
        """Direkt nach einer Kopplung oder Code-Einlösung sichern, wer aktiviert hat."""
        if request.method == "POST" and response.status_code in (200, 302, 303) and request.path in (
                "/reseller/pairings/claim", "/admin/v073/pairings/claim", "/v1/pair/status", "/v1/setup/redeem", "/v1/setup/redeem-token"):
            try:
                support.record_origins()
            except Exception:      # die Kopplung selbst darf daran nie scheitern
                app.logger.exception("control center: origin deferred")
        return response

    @app.after_request
    def cc_adopt_reports(response):
        if request.method == "POST" and response.status_code == 200 and request.path in ("/v1/device/epicare", "/epicare/help"):
            try:
                body = request.get_json(silent=True) if request.is_json else None
                if request.path == "/epicare/help" or (isinstance(body, dict) and body.get("action") in ("report","report_context")):
                    support.sync()
            except Exception:      # die Meldung ist gespeichert, der nächste Aufruf holt die Zuordnung nach
                app.logger.exception("control center: routing deferred")
        return response

    @app.post("/v1/device/epicare/support")
    def cc_device_support():
        who_ = identity()
        if who_ is None:
            return jsonify(error="device_not_authorized"), 401
        if request.content_length is None or request.content_length > 2048:
            return jsonify(error="invalid_request"), 400
        data = request.get_json(silent=True)
        try:
            if not isinstance(data, dict):
                raise Refused("invalid")
            if data == {"action": "status"}:
                response = jsonify(cases=support.device_status(*who_))
            elif set(data) == {"action", "question", "answer"} and data["action"] == "answer":
                support.answer(*who_, data["question"], data["answer"])
                response = jsonify(ok=True)
            else:
                raise Refused("invalid")
        except (Refused, NotFound):
            return jsonify(error="invalid_or_unavailable"), 400
        response.headers["Cache-Control"] = "no-store, private"
        return response
