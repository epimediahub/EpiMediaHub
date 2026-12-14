"""EpiMediaHub 1.1.0 additive device setting. Import from provisioning/wsgi.py."""
from __future__ import annotations

import hashlib
import hmac
import sqlite3

from flask import abort, redirect, request, session, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS simple_mode_v1100 (
  device_row_id INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
  policy TEXT NOT NULL DEFAULT 'local' CHECK(policy IN ('local', 'on', 'off')),
  revision INTEGER NOT NULL DEFAULT 0,
  reported INTEGER CHECK(reported IN (0,1)),
  reported_revision INTEGER,
  reported_at TEXT
);
CREATE TRIGGER IF NOT EXISTS simple_mode_v1100_reassign
AFTER UPDATE OF customer_id,device_id ON devices
WHEN NEW.customer_id IS NOT OLD.customer_id OR NEW.device_id IS NOT OLD.device_id
BEGIN
  UPDATE simple_mode_v1100 SET policy='local', revision=revision+1,
      reported=NULL, reported_revision=NULL, reported_at=NULL WHERE device_row_id=NEW.id;
END;
"""
QUERY = """
SELECT d.id,d.platform,d.customer_id,d.config_version,
       COALESCE(s.policy,'local') AS policy, COALESCE(s.revision,0) AS revision,
       s.reported,s.reported_revision,s.reported_at
FROM devices d JOIN customers c ON c.id=d.customer_id
LEFT JOIN simple_mode_v1100 s ON s.device_row_id=d.id
WHERE d.enabled=1 AND c.enabled=1
"""


def supported(row):
    return row and any(p in (row["platform"] or "").lower() for p in ("android", "fire"))


def install(app, db):
    if app.extensions.get("epimediahub_simple_mode"):
        return
    if not app.extensions.get("epimediahub_dashboard_security"):
        raise RuntimeError("The dashboard CSRF module must be enabled first")
    with db() as con:
        con.executescript(SCHEMA)

    @app.context_processor
    def simple_mode_states():
        if request.endpoint != "dashboard" or not session.get("admin"):
            return {}
        with db() as con:
            return {"v1100_states": {row["id"]: dict(row) for row in con.execute(QUERY) if supported(row)}}

    @app.post("/admin/devices/<int:device_id>/simple-mode")
    def v1100_set_mode(device_id):
        if not session.get("admin"):
            abort(403)
        csrf = session.get("_dashboard_csrf")
        if not csrf or not hmac.compare_digest(csrf.encode(), request.form.get("_dashboard_csrf", "").encode()):
            abort(403)
        policy = request.form.get("policy", "")
        if policy not in ("local", "on", "off"):
            abort(400)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(QUERY + " AND d.id=?", (device_id,)).fetchone()
            if not supported(row):
                abort(404)
            if (request.form.get("revision") != str(row["revision"]) or
                    request.form.get("owner") != str(row["customer_id"])):
                abort(409, "Gerät wurde geändert. Bitte die Seite neu laden.")
            if row["policy"] != policy:
                con.execute("""
                    INSERT INTO simple_mode_v1100(device_row_id,policy,revision) VALUES(?,?,1)
                    ON CONFLICT(device_row_id) DO UPDATE SET policy=excluded.policy, revision=revision+1
                """, (device_id, policy))
                con.execute("""INSERT INTO audit_log
                    (actor_type,action,entity_type,entity_id,detail_json,created_at)
                    VALUES('admin','simple_mode','device',?,?,strftime('%Y-%m-%dT%H:%M:%SZ','now'))""",
                    (device_id, app.json.dumps({"policy": policy})))
        return redirect(url_for("dashboard", _anchor=f"device-{device_id}"), code=303)

    @app.after_request
    def simple_mode_sync(response):
        # Extend only already authorized, successful config reads and acknowledgements.
        # Neither the playlist version nor the receiver's sync status is repurposed.
        if response.status_code != 200 or not response.is_json or (
            (request.method, request.path) not in {
                ("GET", "/v1/device/config"), ("POST", "/v1/device/sync-result")
            }
        ):
            return response
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or not auth[7:].strip():
            return response
        owner = hashlib.sha256(auth[7:].strip().encode()).hexdigest()
        payload = response.get_json(silent=True)
        if not isinstance(payload, dict):
            return response
        report = request.method == "POST"
        if report:
            body = request.get_json(silent=True)
            if not isinstance(body, dict) or body.get("status") != "ok":
                return response
            value = body.get("simple_mode")
            if (not isinstance(value, dict) or type(value.get("enabled")) is not bool
                    or type(value.get("revision")) is not int):
                return response
        try:
            with db() as con:
                if report:
                    con.execute("BEGIN IMMEDIATE")
                row = con.execute(QUERY + " AND d.session_token_hash=?", (owner,)).fetchone()
                if not supported(row):
                    return response
                if not report:
                    if payload.get("customer_id", row["customer_id"]) != row["customer_id"]:
                        return response
                    payload["simple_mode"] = {"policy": row["policy"], "revision": row["revision"]}
                    response.set_data(app.json.dumps(payload))
                    response.headers["Cache-Control"] = "no-store, private"
                elif (value["revision"] == row["revision"] and body.get("config_version") == row["config_version"]
                      and (row["policy"] == "local" or value["enabled"] == (row["policy"] == "on"))):
                    con.execute("""
                        INSERT INTO simple_mode_v1100(device_row_id, reported, reported_revision, reported_at)
                        VALUES(?,?,?,strftime('%Y-%m-%dT%H:%M:%SZ','now'))
                        ON CONFLICT(device_row_id) DO UPDATE SET
                          reported=excluded.reported, reported_revision=excluded.reported_revision,
                          reported_at=excluded.reported_at
                        WHERE reported IS NOT excluded.reported OR reported_revision IS NOT excluded.reported_revision
                    """, (row["id"], int(value["enabled"]), value["revision"]))
        except sqlite3.Error:
            app.logger.warning("Simple mode sync deferred")
        return response

    app.extensions["epimediahub_simple_mode"] = True
