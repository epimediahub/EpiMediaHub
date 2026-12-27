"""Zwei-Ebenen-Support. Additive Tabellen (cc_*) in der bestehenden EpiCare-Datenbank.

Grundsätze
  * Mandant kommt nie aus URL oder Formular, sondern aus der Server-Session.
  * Jeder Reseller-Zugriff prüft die Zuständigkeit live gegen die
    Provisioning-Datenbank, nicht nur gegen den gespeicherten Fall.
  * Fälle entstehen aus vorhandenen EpiCare-Meldungen (sync). Fällt dieses
    Modul aus, geht keine Meldung verloren und die App läuft weiter.
  * Zwei Datenbanken bedeuten keine gemeinsame Transaktion. Deshalb wird vor
    jeder Geräteabholung erneut geprüft (revalidate_device).
"""
from __future__ import annotations

import json
import re
import secrets

from flask import g, has_request_context

from . import catalog as K
from . import routing

OPEN = ("new", "accepted", "working", "waiting_customer", "waiting_fix", "escalated", "reopened")
OPEN_SQL = "('" + "','".join(OPEN) + "')"
MAX_RETURNS = 1            # danach bleibt eine erneute Eskalation beim Admin
REOPEN_WINDOW = 14 * 86400
MERGE_REOPEN = 7 * 86400   # gleiche Meldung nach Lösung öffnet den alten Fall
RETENTION = 90 * 86400
QUESTION_TTL = 7 * 86400
HEX = re.compile(r"[0-9a-f]{32}\Z")
SENSITIVE = re.compile(
    r"://|\bwww\.|[\w.+-]+@[\w-]+\.|\b\d{1,3}(?:\.\d{1,3}){3}\b|"
    r"(?:pass(?:wor[dt])?|kennwort|user(?:name)?|benutzername|token|api.?key)\s*[:=]|\bget\.php\b|\.m3u", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS cc_cases(
 id TEXT PRIMARY KEY, device INTEGER NOT NULL, customer INTEGER NOT NULL, issue TEXT NOT NULL,
 incident TEXT, diag TEXT NOT NULL, status TEXT NOT NULL, level INTEGER NOT NULL CHECK(level IN (1,2)),
 reseller INTEGER, route_reason TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 0,
 returns INTEGER NOT NULL DEFAULT 0, solution TEXT, created INTEGER NOT NULL, updated INTEGER NOT NULL,
 resolved INTEGER, version INTEGER NOT NULL DEFAULT 1, CHECK(level=2 OR reseller IS NOT NULL));
CREATE INDEX IF NOT EXISTS cc_cases_reseller ON cc_cases(reseller,status,updated);
CREATE INDEX IF NOT EXISTS cc_cases_queue ON cc_cases(level,status,updated);
CREATE INDEX IF NOT EXISTS cc_cases_device ON cc_cases(device,issue,created);
CREATE TABLE IF NOT EXISTS cc_report_context(report TEXT PRIMARY KEY, digest TEXT NOT NULL, details TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cc_case_context(case_id TEXT PRIMARY KEY, digest TEXT NOT NULL, details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cc_case_reports(report TEXT PRIMARY KEY, case_id TEXT NOT NULL, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS cc_case_reports_case ON cc_case_reports(case_id);
CREATE TABLE IF NOT EXISTS cc_history(id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, created INTEGER NOT NULL,
 role TEXT NOT NULL, actor INTEGER, action TEXT NOT NULL, from_status TEXT, to_status TEXT,
 detail TEXT NOT NULL DEFAULT '{}', scope INTEGER);
CREATE INDEX IF NOT EXISTS cc_history_case ON cc_history(case_id,id);
CREATE TABLE IF NOT EXISTS cc_escalations(id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, reseller INTEGER NOT NULL,
 created INTEGER NOT NULL, reason TEXT NOT NULL, repeatable TEXT NOT NULL, wish TEXT NOT NULL, note TEXT NOT NULL,
 snapshot TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS cc_escalations_case ON cc_escalations(case_id,id);
CREATE TABLE IF NOT EXISTS cc_questions(id TEXT PRIMARY KEY, case_id TEXT NOT NULL, device INTEGER NOT NULL, customer INTEGER NOT NULL,
 template TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, answer TEXT, answered INTEGER,
 state TEXT NOT NULL DEFAULT 'open');
CREATE INDEX IF NOT EXISTS cc_questions_case ON cc_questions(case_id,state);
CREATE TABLE IF NOT EXISTS cc_commands(id TEXT PRIMARY KEY, case_id TEXT NOT NULL, device INTEGER NOT NULL,
 reseller INTEGER, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS cc_commands_device ON cc_commands(device);
CREATE TABLE IF NOT EXISTS cc_updates(generation TEXT PRIMARY KEY, case_id TEXT NOT NULL, device INTEGER NOT NULL,
 reseller INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cc_permissions(reseller INTEGER PRIMARY KEY, actions TEXT NOT NULL DEFAULT '[]',
 update_build INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cc_origins(device_id TEXT NOT NULL, customer INTEGER NOT NULL, reseller INTEGER, kind TEXT NOT NULL,
 at TEXT NOT NULL, PRIMARY KEY(device_id,customer));
CREATE TABLE IF NOT EXISTS cc_confirmations(device INTEGER PRIMARY KEY, reseller INTEGER NOT NULL, basis TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cc_known(incident TEXT PRIMARY KEY, note TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cc_alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, audience INTEGER NOT NULL, kind TEXT NOT NULL,
 case_id TEXT NOT NULL, created INTEGER NOT NULL, acknowledged INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS cc_alerts_once ON cc_alerts(audience,kind,case_id) WHERE acknowledged=0;
CREATE TABLE IF NOT EXISTS cc_prefs(audience INTEGER PRIMARY KEY, quiet_from INTEGER NOT NULL, quiet_to INTEGER NOT NULL);
"""
TABLES = ("cc_report_context", "cc_case_context", "cc_cases", "cc_case_reports", "cc_history", "cc_escalations", "cc_questions", "cc_commands", "cc_updates",
          "cc_permissions", "cc_origins", "cc_confirmations", "cc_known", "cc_alerts", "cc_prefs")


class Refused(ValueError):
    """Verständliche Ablehnung für die Oberfläche."""


class NotFound(LookupError):
    """Nicht vorhanden oder nicht sichtbar. Nach außen nicht unterscheidbar."""


def pick(value, allowed, message="Bitte eine gültige Auswahl treffen."):
    if type(value) is not str or value not in allowed:
        raise Refused(message)
    return value


def clean_note(text, limit=500):
    text = " ".join(str(text or "").split())
    if len(text) > limit:
        raise Refused(f"Die Notiz darf höchstens {limit} Zeichen haben.")
    if SENSITIVE.search(text):
        raise Refused("Bitte keine Adressen, Zugangsdaten oder E-Mail-Adressen in Notizen schreiben.")
    return text


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class SupportStore:
    def __init__(self, store, db, validate_command, question_build=0):
        """question_build: kleinste App-Buildnummer, die Rückfragen anzeigen kann. 0 = noch keine."""
        self.store, self.db, self.validate_command = store, db, validate_command
        self.question_build = question_build
        self._pruned = 0
        with store.tx() as c:
            for statement in SCHEMA.split(";"):   # executescript würde die Transaktion vorzeitig beenden
                if statement.strip():
                    c.execute(statement)

    @property
    def now(self):
        return self.store.clock()

    # ---------- Zuständigkeit ----------
    def _route(self, c, con, device):
        confirmed = c.execute("SELECT basis FROM cc_confirmations WHERE device=?", (device,)).fetchone()

        def activated_by(device_id, customer):
            row = c.execute("SELECT reseller FROM cc_origins WHERE device_id=? AND customer=?", (device_id, customer)).fetchone()
            return row[0] if row else None
        return routing.resolve(con, device, confirmed[0] if confirmed else None, activated_by)

    def _capture_origins(self, c, con):
        """Dauerhaft festhalten, wer ein Gerät aktiviert hat. Es zählt die jeweils letzte Aktivierung.

        Kopplungen löscht der Bestandsserver nach Ablauf, deshalb wird hier zeitnah kopiert.
        Beleg ist der Protokolleintrag, den der Server bei einer Reseller-Aktion selbst schreibt.
        Ohne eindeutigen Beleg bleibt reseller leer und der Fall geht an den Admin.
        """
        def keep(device_id, customer, reseller, kind, at):
            c.execute("""INSERT INTO cc_origins VALUES(?,?,?,?,?) ON CONFLICT(device_id,customer) DO UPDATE SET
                reseller=CASE WHEN excluded.at=cc_origins.at AND excluded.reseller IS NOT cc_origins.reseller
                    THEN NULL ELSE excluded.reseller END,
                kind=excluded.kind,at=excluded.at WHERE excluded.at>=cc_origins.at""", (device_id, customer, reseller, kind, at))

        def customer_of(row):
            try:
                return json.loads(row["detail_json"]).get("customer_id")
            except (ValueError, AttributeError):
                return None
        for p in con.execute("SELECT id,device_id,customer_id,claimed_at FROM pairings WHERE customer_id IS NOT NULL AND claimed_at IS NOT NULL").fetchall():
            proof = con.execute("""SELECT actor_id,detail_json FROM audit_log WHERE actor_type='reseller' AND action='claim'
                AND entity_type='pairing' AND entity_id=? ORDER BY id DESC LIMIT 1""", (p["id"],)).fetchone()
            keep(p["device_id"], p["customer_id"], proof["actor_id"] if proof and customer_of(proof) == p["customer_id"] else None, "pairing", p["claimed_at"])
        # Zeitnähe ist kein Beweis: Nur exakt mit der Aktivierungs-ID
        # verknüpfte Audit-Einträge dürfen die Betreuung übertragen.
        mark = c.execute("SELECT MAX(at) FROM cc_origins WHERE kind='code'").fetchone()[0] or ""
        for a in con.execute("""SELECT id,device_id,customer_id,created_at,redeemed_at FROM activations
                WHERE redeemed_at IS NOT NULL AND device_id IS NOT NULL AND redeemed_at>=?""", (mark[:13],)).fetchall():
            proof = con.execute("""SELECT actor_id,detail_json FROM audit_log
                WHERE actor_type='reseller' AND action='create' AND entity_type='activation'
                AND entity_id=? ORDER BY id DESC LIMIT 1""", (a["id"],)).fetchone()
            keep(a["device_id"], a["customer_id"], proof["actor_id"] if proof and customer_of(proof) == a["customer_id"] else None,
                 "code", a["redeemed_at"])

    def route(self, device):
        with self.db() as con, self.store.tx() as c:
            return self._route(c, con, device)

    # ---------- interne Schreibhelfer ----------
    def _log(self, c, case, role, actor, action, to=None, scope=None, **detail):
        c.execute("""INSERT INTO cc_history(case_id,created,role,actor,action,from_status,to_status,detail,scope)
                     VALUES(?,?,?,?,?,?,?,?,?)""",
                  (case["id"], self.now, role, actor, action, case["status"], to or case["status"], dumps(detail), scope))

    def _alert(self, c, audience, kind, case_id):
        c.execute("INSERT OR IGNORE INTO cc_alerts(audience,kind,case_id,created) VALUES(?,?,?,?)",
                  (audience or 0, kind, case_id, self.now))

    def _cancel_commands(self, c, where, params):
        ids = [r[0] for r in c.execute(
            f"""SELECT x.id FROM cc_commands x JOIN commands m ON m.id=x.id
                WHERE m.status IN ('queued','claimed') AND {where}""", params)]
        for cid in ids:
            c.execute("UPDATE commands SET status='cancelled',finished=? WHERE id=?", (self.now, cid))
        return len(ids)

    def _mirror(self, c, case_id, status):
        """Status in den bestehenden EpiCare-Meldungen nachziehen, damit App 2.1.0 ihn anzeigt."""
        state = "resolved" if status == "resolved" else "open" if status in {"new", "reopened"} else "working"
        c.execute("UPDATE reports SET status=? WHERE id IN (SELECT report FROM cc_case_reports WHERE case_id=?)", (state, case_id))
        for (incident,) in c.execute("""SELECT DISTINCT incident FROM reports WHERE incident IS NOT NULL
                AND id IN (SELECT report FROM cc_case_reports WHERE case_id=?)""", (case_id,)).fetchall():
            pending = c.execute("SELECT 1 FROM reports WHERE incident=? AND status<>'resolved' LIMIT 1", (incident,)).fetchone()
            c.execute("UPDATE incidents SET status=? WHERE id=?", ("working" if pending else "resolved", incident))

    def _move(self, c, case, status, **fields):
        """Übergang nur, wenn der Fall seit dem Lesen unverändert ist."""
        fields.update(status=status, updated=self.now)
        fields["resolved"] = self.now if status == "resolved" else None
        columns = ",".join(f"{k}=?" for k in fields)
        done = c.execute(f"UPDATE cc_cases SET {columns},version=version+1 WHERE id=? AND version=?",
                         (*fields.values(), case["id"], case["version"])).rowcount
        if done != 1:
            raise Refused("Der Fall wurde inzwischen geändert. Bitte neu laden.")
        self._mirror(c, case["id"], status)
        if status == "resolved":
            c.execute("UPDATE cc_questions SET state='closed' WHERE case_id=? AND state='open'", (case["id"],))
            self._cancel_commands(c, "x.case_id=?", (case["id"],))
            c.execute("DELETE FROM cc_alerts WHERE case_id=? AND acknowledged=0", (case["id"],))

    # ---------- Meldungen übernehmen und Zuständigkeit nachführen ----------
    def record_origins(self):
        with self.db() as con, self.store.tx() as c:
            self._capture_origins(c, con)

    def _fresh(self):
        """Höchstens ein Abgleich pro Seitenaufruf. Zugriffe prüfen die Zuständigkeit zusätzlich live."""
        if has_request_context():
            if g.get("cc_synced"):
                return
            g.cc_synced = True
        self.sync()

    def sync(self, device=None):
        with self.db() as con, self.store.tx() as c:
            self._capture_origins(c, con)
            where, params = ("AND r.device=?", (device,)) if device else ("", ())
            fresh = c.execute(f"""SELECT r.* FROM reports r LEFT JOIN cc_case_reports m ON m.report=r.id
                WHERE m.report IS NULL AND r.status<>'resolved' {where} ORDER BY r.created,r.id LIMIT 500""", params).fetchall()
            for report in fresh:
                self._adopt(c, con, report)
            where, params = ("AND device=?", (device,)) if device else ("", ())
            for case in c.execute(f"""SELECT * FROM cc_cases WHERE status IN {OPEN_SQL} {where}
                                      ORDER BY updated DESC LIMIT 2000""", params).fetchall():
                self._reroute(c, con, case)
            # Vorfall in der alten EpiCare-Ansicht gelöst: Fälle folgen.
            for case in c.execute(f"""SELECT * FROM cc_cases k WHERE status IN {OPEN_SQL}
                    AND EXISTS(SELECT 1 FROM cc_case_reports m JOIN reports r ON r.id=m.report WHERE m.case_id=k.id)
                    AND NOT EXISTS(SELECT 1 FROM cc_case_reports m JOIN reports r ON r.id=m.report
                                   WHERE m.case_id=k.id AND r.status<>'resolved')""").fetchall():
                self._log(c, case, "admin", None, "resolve", "resolved", case["reseller"], solution="incident")
                self._move(c, case, "resolved", solution="incident")
            c.execute("UPDATE cc_questions SET state='expired' WHERE state='open' AND expires<=?", (self.now,))
            if self.now - self._pruned > 86400:
                self._prune(c)
                customers = {r[0] for r in con.execute("SELECT id FROM customers")}
                for (gone,) in c.execute("SELECT DISTINCT customer FROM cc_origins").fetchall():
                    if gone not in customers:
                        c.execute("DELETE FROM cc_origins WHERE customer=?", (gone,))
                self._pruned = self.now

    def _adopt(self, c, con, report):
        ctx = c.execute("SELECT digest,details FROM cc_report_context WHERE report=?", (report["id"],)).fetchone()
        digest = ctx["digest"] if ctx else ""
        twin = c.execute(f"""SELECT k.* FROM cc_cases k LEFT JOIN cc_case_context x ON x.case_id=k.id
            WHERE device=? AND customer=? AND issue=? AND COALESCE(x.digest,'')=? AND
            (status IN {OPEN_SQL} OR (status='resolved' AND resolved>? AND solution NOT IN ('device_moved','device_removed')))
            ORDER BY created DESC LIMIT 1""",
                         (report["device"], report["customer"], report["issue"], digest, self.now - MERGE_REOPEN)).fetchone()
        if twin:
            c.execute("INSERT INTO cc_case_reports VALUES(?,?,?)", (report["id"], twin["id"], report["created"]))
            if twin["status"] == "resolved":
                self._log(c, twin, "customer", None, "reopen", "reopened", twin["reseller"])
                self._move(c, twin, "reopened", solution=None, diag=report["diag"], incident=report["incident"])
                self._alert(c, twin["reseller"] if twin["level"] == 1 else 0, "reopened", twin["id"])
            else:
                self._log(c, twin, "customer", None, "repeat", scope=twin["reseller"])
                c.execute("UPDATE cc_cases SET updated=?,version=version+1 WHERE id=?", (self.now, twin["id"]))
                self._mirror(c, twin["id"], twin["status"])
            return
        route = self._route(c, con, report["device"])
        case_id = secrets.token_hex(16)
        level = 1 if route.reseller else 2
        c.execute("""INSERT INTO cc_cases(id,device,customer,issue,incident,diag,status,level,reseller,route_reason,created,updated)
                     VALUES(?,?,?,?,?,?,'new',?,?,?,?,?)""",
                  (case_id, report["device"], report["customer"], report["issue"], report["incident"], report["diag"],
                   level, route.reseller, route.reason, report["created"], self.now))
        c.execute("INSERT INTO cc_case_reports VALUES(?,?,?)", (report["id"], case_id, report["created"]))
        if ctx:
            c.execute("INSERT INTO cc_case_context VALUES(?,?,?)",(case_id,digest,ctx["details"]))
        case = c.execute("SELECT * FROM cc_cases WHERE id=?", (case_id,)).fetchone()
        self._log(c, case, "customer", None, "created", scope=route.reseller, reason=route.reason)
        self._alert(c, route.reseller, "new_case", case_id)

    def _reroute(self, c, con, case, force=False):
        route = self._route(c, con, case["device"])
        if route.reason in {"missing", "unassigned"} or (route.customer is not None and route.customer != case["customer"]):
            solution = "device_removed" if route.reason == "missing" else "device_moved"
            self._log(c, case, "system", None, "resolve", "resolved", None, solution=solution)
            # Neuer Besitzer erbt weder Fall noch Diagnose des alten Kunden.
            self._move(c, case, "resolved", solution=solution, reseller=None, level=2, diag="{}", route_reason=route.reason)
            return
        if route.reseller == case["reseller"]:
            if case["reseller"] is None and route.reason != case["route_reason"]:
                c.execute("UPDATE cc_cases SET route_reason=? WHERE id=?", (route.reason, case["id"]))
            return
        old = case["reseller"]
        if old is None and not force and case["status"] not in {"new", "reopened"}:
            return   # Admin arbeitet bereits daran: nicht unter der Hand wegnehmen
        cancelled = self._cancel_commands(c, "x.case_id=? AND x.reseller IS NOT NULL", (case["id"],))
        c.execute("UPDATE cc_questions SET state='closed' WHERE case_id=? AND state='open'", (case["id"],))
        if old is not None:
            c.execute("DELETE FROM cc_alerts WHERE audience=? AND case_id=?", (old, case["id"]))
        hand_over = route.reseller is not None and (case["level"] == 1 or old is None)
        status = "new" if hand_over or case["level"] == 1 else case["status"]
        self._log(c, case, "system", None, "routed", status, None, old=old, new=route.reseller if hand_over else None,
                  reason=route.reason, cancelled=cancelled)
        self._move(c, case, status, reseller=route.reseller if hand_over else None, level=1 if hand_over else 2,
                   route_reason=route.reason, returns=0 if hand_over else case["returns"])
        if hand_over:
            row = dict(case, status=status)
            self._log(c, row, "system", None, "created", scope=route.reseller, reason=route.reason)
        self._alert(c, route.reseller if hand_over else 0, "new_case", case["id"])

    def _prune(self, c):
        old = self.now - RETENTION
        for (cid,) in c.execute("SELECT id FROM cc_cases WHERE status='resolved' AND resolved<?", (old,)).fetchall():
            for table in ("cc_case_context", "cc_case_reports", "cc_history", "cc_escalations", "cc_questions", "cc_commands", "cc_updates", "cc_alerts"):
                c.execute(f"DELETE FROM {table} WHERE case_id=?", (cid,))
            c.execute("DELETE FROM cc_cases WHERE id=?", (cid,))
        c.execute("DELETE FROM cc_report_context WHERE report NOT IN (SELECT id FROM reports)")
        c.execute("DELETE FROM cc_alerts WHERE created<?", (old,))
        c.execute("DELETE FROM cc_known WHERE incident NOT IN (SELECT id FROM incidents)")

    # ---------- Lesen ----------
    def _case(self, c, con, case_id, reseller=None):
        if type(case_id) is not str or not HEX.fullmatch(case_id):
            raise NotFound()
        if reseller is None:
            row = c.execute("SELECT * FROM cc_cases WHERE id=?", (case_id,)).fetchone()
        else:
            row = c.execute("SELECT * FROM cc_cases WHERE id=? AND reseller=?", (case_id, reseller)).fetchone()
            if row is not None:
                route = self._route(c, con, row["device"])
                if route.reseller != reseller or route.customer != row["customer"]:
                    row = None      # Zuständigkeit ist inzwischen erloschen
        if row is None:
            raise NotFound()
        return row

    def queue(self, reseller=None, view="todo", limit=200):
        """view: todo | waiting | reseller (nur Admin) | escalated (nur Reseller) | resolved"""
        self._fresh()
        waiting = "('waiting_customer','waiting_fix')"
        clauses = {
            "todo": f"status IN {OPEN_SQL} AND status NOT IN {waiting} AND level=" + ("1" if reseller else "2"),
            "waiting": f"status IN {waiting} AND level=" + ("1" if reseller else "2"),
            "escalated": f"status IN {OPEN_SQL} AND level=2", "reseller": f"status IN {OPEN_SQL} AND level=1",
            "resolved": "status='resolved'"}
        clause = clauses[pick(view, clauses)]
        params = ()
        if reseller is not None:
            clause += " AND reseller=?"
            params = (reseller,)
        with self.db() as con, self.store.tx() as c:
            rows = [dict(r) for r in c.execute(f"""SELECT k.*,(SELECT COUNT(*) FROM cc_case_reports m WHERE m.case_id=k.id) reports,
                EXISTS(SELECT 1 FROM cc_known n WHERE n.incident=k.incident) known,
                COALESCE((SELECT details FROM cc_case_context x WHERE x.case_id=k.id),'{{}}') context FROM cc_cases k WHERE {clause}
                ORDER BY priority DESC,CASE status WHEN 'reopened' THEN 0 WHEN 'escalated' THEN 1 WHEN 'new' THEN 2 ELSE 3 END,updated DESC LIMIT ?""",
                                               (*params, limit))]
            if reseller is not None:   # auch gelöste Fälle verschwinden, sobald die Zuständigkeit endet
                live = {d: self._route(c, con, d) for d in {r["device"] for r in rows}}
                rows = [r for r in rows if live[r["device"]].reseller == reseller and live[r["device"]].customer == r["customer"]]
        for row in rows:
            row["diag"] = json.loads(row["diag"])
            row["context"] = json.loads(row["context"])
        return rows

    def counts(self, reseller=None):
        self._fresh()
        own = "AND reseller=?" if reseller is not None else ""
        params = (reseller,) if reseller is not None else ()
        level = 1 if reseller is not None else 2
        with self.store.tx() as c:
            def n(sql):
                return c.execute(f"SELECT COUNT(*) FROM cc_cases WHERE {sql} {own}", params).fetchone()[0]
            waiting = "('waiting_customer','waiting_fix')"
            return {"todo": n(f"status IN {OPEN_SQL} AND status NOT IN {waiting} AND level={level}"),
                    "waiting": n(f"status IN {waiting} AND level={level}"),
                    "escalated": n(f"status IN {OPEN_SQL} AND level=2"),
                    "reseller": n(f"status IN {OPEN_SQL} AND level=1")}

    def detail(self, case_id, reseller=None):
        self._fresh()
        with self.db() as con, self.store.tx() as c:
            row = self._case(c, con, case_id, reseller)
            case = dict(row, diag=json.loads(row["diag"]))
            ctx=c.execute("SELECT details FROM cc_case_context WHERE case_id=?",(case_id,)).fetchone()
            case["context"]=json.loads(ctx[0]) if ctx else {}
            scope, params = ("AND scope=?", (case_id, reseller)) if reseller is not None else ("", (case_id,))
            case["history"] = [dict(r, detail=json.loads(r["detail"])) for r in c.execute(
                f"SELECT * FROM cc_history WHERE case_id=? {scope} ORDER BY id DESC", params)]
            own, params = ("AND reseller=?", (case_id, reseller)) if reseller is not None else ("", (case_id,))
            case["escalations"] = [dict(r, snapshot=json.loads(r["snapshot"])) for r in c.execute(
                f"SELECT * FROM cc_escalations WHERE case_id=? {own} ORDER BY id DESC", params)]
            case["commands"] = [dict(r, diag=json.loads(r["diag"]) if r["diag"] else None) for r in c.execute(
                f"""SELECT m.id,m.action,m.status,m.created,m.expires,r.diag,x.reseller FROM cc_commands x JOIN commands m ON m.id=x.id
                    LEFT JOIN command_results r ON r.id=m.id WHERE x.case_id=? {own.replace('reseller', 'x.reseller')} ORDER BY m.created DESC LIMIT 20""", params)]
            first = min((h["created"] for h in case["history"]), default=case["created"])
            case["questions"] = [dict(r) for r in c.execute(
                "SELECT * FROM cc_questions WHERE case_id=? AND created>=? ORDER BY created DESC", (case_id, first))]
            case["reports"] = c.execute("SELECT COUNT(*) FROM cc_case_reports WHERE case_id=?", (case_id,)).fetchone()[0]
            case["known"] = (c.execute("SELECT note FROM cc_known WHERE incident=?", (case["incident"],)).fetchone() or [None])[0]
            state = c.execute("SELECT * FROM device_state WHERE device=? AND customer=?", (case["device"], case["customer"])).fetchone()
            case["state"] = dict(state) if state else None
            case["remote_allowed"] = self.store._remote_allowed(c, case["device"], case["customer"])
            case["remote_on"] = self.store._flag(c, "remote")
            case["can_ask"] = bool(self.question_build and state and state["build"] >= self.question_build)
            similar = f"""SELECT COUNT(DISTINCT k.customer) customers,COUNT(DISTINCT k.reseller) resellers FROM cc_cases k
                          WHERE k.incident=? AND k.id<>? AND status IN {OPEN_SQL}"""
            # Reseller sieht ausschließlich Betroffene aus den eigenen Fällen.
            sim = c.execute(similar + (" AND k.reseller=?" if reseller is not None else ""),
                            (case["incident"], case_id, *(() if reseller is None else (reseller,)))).fetchone()
            case["similar"] = sim["customers"]
            case["similar_resellers"] = sim["resellers"] if reseller is None else None
            live = self._route(c, con, case["device"])
            case["route"] = live
            case["permissions"] = self._permission(c, case["reseller"]) if case["reseller"] else None
            c.execute("UPDATE cc_alerts SET acknowledged=1 WHERE audience=? AND case_id=? AND acknowledged=0", (reseller or 0, case_id))
        return case

    # ---------- Bearbeiten ----------
    def act(self, case_id, version, action, reseller=None, **data):
        """Ein Arbeitsschritt. reseller=None bedeutet Admin."""
        role, actor = ("admin", None) if reseller is None else ("reseller", reseller)
        with self.db() as con, self.store.tx() as c:
            case = self._case(c, con, case_id, reseller)
            if case["version"] != version:
                raise Refused("Der Fall wurde inzwischen geändert. Bitte prüfe den neuen Stand.")
            open_, status, scope = case["status"] in OPEN, case["status"], case["reseller"]
            mine = case["level"] == (2 if reseller is None else 1)

            def need(condition, message="Dieser Schritt ist im aktuellen Status nicht möglich."):
                if not condition:
                    raise Refused(message)

            if action == "reopen":
                need(status == "resolved" and case["resolved"] > self.now - REOPEN_WINDOW and
                     case["solution"] not in ("device_moved", "device_removed"))
                need(reseller is None or case["level"] == 1, "Diesen Fall hat der Admin gelöst. Der Kunde kann ihn erneut melden.")
                self._log(c, case, role, actor, "reopen", "reopened", scope)
                self._move(c, case, "reopened", solution=None)
                self._alert(c, scope if case["level"] == 1 else 0, "reopened", case_id)
                return
            need(open_)
            if action == "note":
                note = clean_note(data.get("note"))
                need(note, "Bitte eine Notiz eingeben.")
                shared = reseller is not None or data.get("shared") is True
                self._log(c, case, role, actor, "note", scope=scope if shared else None, note=note)
                c.execute("UPDATE cc_cases SET updated=?,version=version+1 WHERE id=?", (self.now, case_id))
                return
            if action == "take":
                need(reseller is None and case["level"] == 1)
                self._cancel_commands(c, "x.case_id=? AND x.reseller IS NOT NULL", (case_id,))
                self._log(c, case, role, actor, "take", "accepted", scope)
                self._move(c, case, "accepted", level=2)
                return
            need(mine, "Der Fall liegt gerade nicht bei dir.")
            if action == "accept":
                need(status in {"new", "reopened", "escalated"})
                self._log(c, case, role, actor, "accept", "accepted", scope)
                self._move(c, case, "accepted")
            elif action == "work":
                need(status != "working")
                self._log(c, case, role, actor, "work", "working", scope)
                self._move(c, case, "working")
            elif action == "wait_fix":
                need(reseller is None and status != "waiting_fix")
                self._log(c, case, role, actor, "wait_fix", "waiting_fix", scope)
                self._move(c, case, "waiting_fix")
            elif action == "ask":
                template = pick(data.get("question"), K.QUESTIONS)
                state = c.execute("SELECT build FROM device_state WHERE device=? AND customer=?", (case["device"], case["customer"])).fetchone()
                need(self.question_build and state and state["build"] >= self.question_build,
                     "Die App-Version auf diesem Gerät kann noch keine Rückfragen anzeigen.")
                c.execute("UPDATE cc_questions SET state='closed' WHERE case_id=? AND state='open'", (case_id,))
                c.execute("INSERT INTO cc_questions(id,case_id,device,customer,template,created,expires) VALUES(?,?,?,?,?,?,?)",
                          (secrets.token_hex(16), case_id, case["device"], case["customer"], template, self.now, self.now + QUESTION_TTL))
                self._log(c, case, role, actor, "ask", "waiting_customer", scope, question=template)
                self._move(c, case, "waiting_customer")
            elif action == "resolve":
                solution = pick(data.get("solution"), K.SOLUTIONS, "Bitte auswählen, was geholfen hat.")
                self._log(c, case, role, actor, "resolve", "resolved", scope, solution=solution)
                self._move(c, case, "resolved", solution=solution)
            elif action == "escalate":
                need(reseller is not None)
                reason = pick(data.get("reason"), K.ESCALATION_REASONS, "Bitte einen Grund auswählen.")
                repeatable = pick(data.get("repeatable"), K.REPEATABLE, "Bitte angeben, ob der Fehler wiederholbar ist.")
                wish = pick(data.get("wish"), K.WISHES, "Bitte den gewünschten nächsten Schritt auswählen.")
                note = clean_note(data.get("note"))
                snapshot = self._snapshot(c, case)
                c.execute("""INSERT INTO cc_escalations(case_id,reseller,created,reason,repeatable,wish,note,snapshot)
                             VALUES(?,?,?,?,?,?,?,?)""", (case_id, reseller, self.now, reason, repeatable, wish, note, dumps(snapshot)))
                self._cancel_commands(c, "x.case_id=? AND x.reseller IS NOT NULL", (case_id,))
                self._log(c, case, role, actor, "escalate", "escalated", scope, reason=reason, wish=wish)
                self._move(c, case, "escalated", level=2, priority=max(case["priority"], int(reason == "security")))
                self._alert(c, 0, "escalated", case_id)
            elif action == "return":
                need(reseller is None and scope is not None, "Diesem Fall ist kein Reseller zugeordnet.")
                need(case["returns"] < MAX_RETURNS, "Der Fall wurde schon einmal zurückgegeben und bleibt jetzt bei dir.")
                need(self._route(c, con, case["device"]).reseller == scope, "Der Reseller ist nicht mehr zuständig.")
                reason = pick(data.get("reason"), K.RETURN_REASONS, "Bitte einen Grund auswählen.")
                self._log(c, case, role, actor, "return", "accepted", scope, reason=reason, note=clean_note(data.get("note")))
                self._move(c, case, "accepted", level=1, returns=case["returns"] + 1)
                self._alert(c, scope, "returned", case_id)
            elif action == "priority":
                need(reseller is None)
                value = 0 if case["priority"] else 1
                self._log(c, case, role, actor, "priority", value=value)
                c.execute("UPDATE cc_cases SET priority=?,updated=?,version=version+1 WHERE id=?", (value, self.now, case_id))
            else:
                raise Refused("Unbekannter Schritt.")

    def _snapshot(self, c, case):
        """Was der Admin bei einer Eskalation braucht, ohne Zugangsdaten und ohne Freitext des Geräts."""
        state = c.execute("SELECT version,build,platform,checked FROM device_state WHERE device=?", (case["device"],)).fetchone()
        done = [{"action": r["action"], "status": r["status"], "created": r["created"]} for r in c.execute(
            "SELECT m.action,m.status,m.created FROM cc_commands x JOIN commands m ON m.id=x.id WHERE x.case_id=? ORDER BY m.created", (case["id"],))]
        asked = [{"question": r["template"], "answer": r["answer"]} for r in c.execute(
            "SELECT template,answer FROM cc_questions WHERE case_id=? ORDER BY created", (case["id"],))]
        return {"issue": case["issue"], "diag": json.loads(case["diag"]), "device": dict(state) if state else {},
                "commands": done, "answers": asked, "reported": case["created"]}

    def confirm_route(self, case_id):
        """Admin bestätigt: Der heutige Reseller des Kunden betreut dieses Gerät."""
        with self.db() as con, self.store.tx() as c:
            case = self._case(c, con, case_id)
            route = self._route(c, con, case["device"])
            if not route.confirmable or case["status"] not in OPEN:
                raise Refused("Hier gibt es nichts zu bestätigen. Bitte zuerst die Kundenzuordnung prüfen.")
            if case["level"] != 2 or case["reseller"] is not None:
                raise Refused("Der Fall ist bereits zugeordnet.")
            c.execute("INSERT INTO cc_confirmations VALUES(?,?,?,?) ON CONFLICT(device) DO UPDATE SET reseller=excluded.reseller,basis=excluded.basis,created=excluded.created",
                      (case["device"], route.owner, route.basis, self.now))
            self._log(c, case, "admin", None, "confirm", reseller=route.owner, reason=route.reason)
            self._reroute(c, con, case, force=True)

    # ---------- Wartung ----------
    def _permission(self, c, reseller):
        """Eigene Rechte des Resellers, sonst der zentrale Standard (Zeile 0), sonst nur Diagnose."""
        row = c.execute("SELECT * FROM cc_permissions WHERE reseller IN (?,0) ORDER BY reseller DESC LIMIT 1", (reseller,)).fetchone()
        if row is None:
            return {"actions": list(K.DEFAULT_ACTIONS), "update_build": 0, "inherited": True}
        return {"actions": json.loads(row["actions"]), "update_build": row["update_build"], "inherited": row["reseller"] == 0}

    def permission(self, reseller=0):
        with self.store.tx() as c:
            return self._permission(c, reseller)

    def individual_permissions(self):
        """Reseller mit Rechten, die vom Standard unabhängig sind."""
        with self.store.tx() as c:
            return {r[0] for r in c.execute("SELECT reseller FROM cc_permissions WHERE reseller<>0")}

    def set_permission(self, reseller, actions, update_build=0, replace_all=False):
        """reseller=0 setzt den Standard. replace_all entfernt dabei alle abweichenden Einzelrechte."""
        actions = sorted(set(actions))
        if not set(actions) <= set(K.DELEGABLE):
            raise Refused("Diese Aktion kann nicht freigegeben werden.")
        if type(update_build) is not int or not 0 <= update_build <= 2_147_483_647:
            raise Refused("Ungültige Buildnummer.")
        with self.db() as con, self.store.tx() as c:
            if reseller != 0 and con.execute("SELECT 1 FROM resellers WHERE id=?", (reseller,)).fetchone() is None:
                raise NotFound()
            if reseller == 0 and replace_all:
                c.execute("DELETE FROM cc_permissions WHERE reseller<>0")
            c.execute("""INSERT INTO cc_permissions VALUES(?,?,?,?) ON CONFLICT(reseller) DO UPDATE SET actions=excluded.actions,
                update_build=excluded.update_build,updated=excluded.updated""", (reseller, dumps(actions), update_build, self.now))
            self._enforce(c)
            self.store._audit(c, "cc_permission_all" if replace_all else "cc_permission", reseller or "standard")

    def reset_permission(self, reseller):
        """Zurück zum zentralen Standard."""
        with self.store.tx() as c:
            c.execute("DELETE FROM cc_permissions WHERE reseller=? AND reseller<>0", (reseller,))
            self._enforce(c)
            self.store._audit(c, "cc_permission_reset", reseller)

    def _enforce(self, c):
        """Offene Aufträge abbrechen, die mit den neuen Rechten nicht mehr erlaubt sind."""
        for r in c.execute("""SELECT x.id,x.reseller,m.action FROM cc_commands x JOIN commands m ON m.id=x.id
                WHERE x.reseller IS NOT NULL AND m.status IN ('queued','claimed')""").fetchall():
            if r["action"] not in self._permission(c, r["reseller"])["actions"]:
                self._cancel_commands(c, "x.id=?", (r["id"],))

    def command(self, case_id, action, reseller=None, params=None):
        """Wartungsauftrag. Rechte, Zuständigkeit, Einwilligung und Auftrag in einer EpiCare-Transaktion."""
        params = self.validate_command(action, params or {})
        now = self.now
        with self.db() as con, self.store.tx() as c:
            case = self._case(c, con, case_id, reseller)
            if case["status"] not in OPEN or case["level"] != (2 if reseller is None else 1):
                raise Refused("Der Fall liegt gerade nicht bei dir.")
            if reseller is not None and action not in self._permission(c, reseller)["actions"]:
                raise Refused("Diese Aktion ist für dich nicht freigegeben. Du kannst den Fall eskalieren.")
            device = case["device"]
            if not self.store._flag(c, "remote"):
                raise Refused("Die Fernwartung ist zentral ausgeschaltet.")
            if not self.store._remote_allowed(c, device, case["customer"]):
                raise Refused("Der Kunde hat die Fernwartung in der App nicht erlaubt.")
            if action == "restore_good" and not self.store._flag(c, "recovery"):
                raise Refused("Die Wiederherstellung ist zentral ausgeschaltet.")
            c.execute("UPDATE commands SET status='expired',finished=? WHERE device=? AND status IN ('queued','claimed') AND expires<=?", (now, device, now))
            if c.execute("SELECT 1 FROM commands WHERE device=? AND action=? AND params=? AND status IN ('queued','claimed')",
                         (device, action, json.dumps(params, sort_keys=True, separators=(",", ":")))).fetchone():
                raise Refused("Dieser Auftrag wartet bereits auf das Gerät.")
            if c.execute("SELECT COUNT(*) FROM commands WHERE device=? AND status IN ('queued','claimed')", (device,)).fetchone()[0] >= 10:
                raise Refused("Es warten schon zu viele Aufträge auf dieses Gerät.")
            cid = secrets.token_hex(16)
            c.execute("INSERT INTO commands(id,device,action,params,status,created,expires) VALUES(?,?,?,?,'queued',?,?)",
                      (cid, device, action, json.dumps(params, sort_keys=True, separators=(",", ":")), now, now + 3600))
            c.execute("INSERT INTO cc_commands VALUES(?,?,?,?,?)", (cid, case_id, device, reseller, now))
            self._log(c, case, "admin" if reseller is None else "reseller", reseller, "command", scope=case["reseller"], command=action)
            c.execute("UPDATE cc_cases SET updated=?,version=version+1 WHERE id=?", (now, case_id))
            return cid

    def revalidate_device(self, device):
        """Unmittelbar vor Abruf oder Übernahme durch das Gerät. Bricht nicht mehr erlaubte Reseller-Aufträge ab."""
        with self.store.tx() as c:
            rows = c.execute("""SELECT x.id,x.case_id,x.reseller,m.action FROM cc_commands x JOIN commands m ON m.id=x.id
                WHERE x.device=? AND x.reseller IS NOT NULL AND m.status='queued'""", (device,)).fetchall()
        if not rows:
            return 0
        with self.db() as con, self.store.tx() as c:
            route = self._route(c, con, device)
            count = 0
            for r in rows:
                case = c.execute("SELECT status,level,reseller,customer FROM cc_cases WHERE id=?", (r["case_id"],)).fetchone()
                valid = (route.reseller == r["reseller"] and case is not None and case["reseller"] == r["reseller"] and case["level"] == 1
                         and route.customer == case["customer"]
                         and case["status"] in OPEN and r["action"] in self._permission(c, r["reseller"])["actions"])
                if not valid:
                    count += c.execute("UPDATE commands SET status='cancelled',finished=? WHERE id=? AND status='queued'", (self.now, r["id"])).rowcount
            return count

    def offer_update(self, case_id, reseller, campaign):
        """Optionales, gerätebezogenes Update über den vorhandenen offiziellen Updatepfad."""
        with self.db() as con, self.store.tx() as c:
            case = self._case(c, con, case_id, reseller)
            build = self._permission(c, reseller)["update_build"]
            if case["level"] != 1 or case["status"] not in OPEN:
                raise Refused("Der Fall liegt gerade nicht bei dir.")
            if not build:
                raise Refused("App-Updates sind für dich nicht freigegeben.")
            if con.execute("""SELECT 1 FROM update_campaigns WHERE expires>? AND (scope='global' OR (scope='device' AND scope_id=?)
                              OR (scope='customer' AND scope_id=?))""", (self.now, case["device"], case["customer"])).fetchone():
                raise Refused("Für dieses Gerät gilt bereits eine Update-Vorgabe des Admins.")
            generation = campaign(con, "device", [case["device"]], "optional", build, 24, self.now)
            c.execute("INSERT INTO cc_updates VALUES(?,?,?,?,?)", (generation, case_id, case["device"], reseller, self.now))
            self._log(c, case, "reseller", reseller, "update", scope=reseller, build=build)

    def withdraw_updates(self, device=None):
        """Nicht mehr autorisierte Update-Empfehlungen zurückziehen."""
        with self.db() as con, self.store.tx() as c:
            sql = "SELECT * FROM cc_updates WHERE created>?"
            params = [self.now - 86400]
            if device is not None:
                sql += " AND device=?"
                params.append(device)
            for r in c.execute(sql, params).fetchall():
                route = self._route(c, con, r["device"])
                case = c.execute("SELECT customer,reseller,level,status FROM cc_cases WHERE id=?", (r["case_id"],)).fetchone()
                policy = con.execute("""SELECT target_build,mode FROM update_campaigns
                    WHERE generation=? AND scope='device' AND scope_id=? AND expires>?""",
                    (r["generation"], r["device"], self.now)).fetchone()
                # Eine später gesetzte Admin-Kampagne darf nie durch das
                # spezifischere optionale Reseller-Geräteupdate verdeckt werden.
                admin_policy = con.execute("""SELECT 1 FROM update_campaigns WHERE expires>?
                    AND (scope='global' OR (scope='customer' AND scope_id=?))""",
                    (self.now, route.customer)).fetchone()
                valid = (policy is not None and policy["mode"] == "optional"
                         and policy["target_build"] == self._permission(c, r["reseller"])["update_build"]
                         and route.reseller == r["reseller"]
                         and case is not None and case["customer"] == route.customer
                         and case["reseller"] == r["reseller"] and case["level"] == 1
                         and case["status"] in OPEN and admin_policy is None)
                if not valid:
                    con.execute("DELETE FROM update_campaigns WHERE generation=? AND scope='device' AND scope_id=?", (r["generation"], r["device"]))
                    c.execute("DELETE FROM cc_updates WHERE generation=?", (r["generation"],))

    # ---------- Vorfälle (nur Admin) ----------
    def incidents(self):
        self._fresh()
        with self.store.tx() as c:
            rows = [dict(r) for r in c.execute(f"""SELECT i.id,i.fingerprint,i.first_seen,i.last_seen,COUNT(DISTINCT k.id) cases,
                COUNT(DISTINCT k.customer) customers,COUNT(DISTINCT k.device) devices,COUNT(DISTINCT k.reseller) resellers,n.note
                FROM incidents i JOIN cc_cases k ON k.incident=i.id AND k.status IN {OPEN_SQL} LEFT JOIN cc_known n ON n.incident=i.id
                GROUP BY i.id ORDER BY customers DESC,i.last_seen DESC LIMIT 100""")]
        for r in rows:
            issue, build, platform, error = json.loads(r.pop("fingerprint"))[:4]
            r.update(issue=issue, build=build, platform=platform, error=error)
        return rows

    def mark_known(self, incident, note):
        note = clean_note(note, 160)
        with self.store.tx() as c:
            if type(incident) is not str or c.execute("SELECT 1 FROM incidents WHERE id=?", (incident,)).fetchone() is None:
                raise NotFound()
            if note:
                c.execute("INSERT INTO cc_known VALUES(?,?,?) ON CONFLICT(incident) DO UPDATE SET note=excluded.note", (incident, note, self.now))
            else:
                c.execute("DELETE FROM cc_known WHERE incident=?", (incident,))
            self.store._audit(c, "cc_known", incident)

    def resolve_incident(self, incident):
        with self.store.tx() as c:
            rows = c.execute(f"SELECT * FROM cc_cases WHERE incident=? AND status IN {OPEN_SQL}", (str(incident),)).fetchall()
            if not rows:
                raise NotFound()
            for case in rows:
                self._log(c, case, "admin", None, "resolve", "resolved", case["reseller"], solution="platform_fix")
                self._move(c, case, "resolved", solution="platform_fix")
            c.execute("DELETE FROM cc_known WHERE incident=?", (incident,))
            self.store._audit(c, "incident_resolved", incident)
            return len(rows)

    # ---------- Gerät / Kunde ----------
    def device_status(self, device, customer):
        self.sync(device)
        with self.store.tx() as c:
            out = []
            for k in c.execute("SELECT * FROM cc_cases WHERE device=? AND customer=? ORDER BY updated DESC LIMIT 20", (device, customer)).fetchall():
                q = c.execute("SELECT id,template FROM cc_questions WHERE case_id=? AND state='open' AND expires>?", (k["id"],self.now)).fetchone()
                ctx = c.execute("SELECT details FROM cc_case_context WHERE case_id=?", (k["id"],)).fetchone()
                state = ("resolved" if k["status"]=="resolved" else "question" if q else
                         "forwarded" if k["status"]=="escalated" else "received" if k["status"] in ("new","reopened") else "working")
                out.append({"id":k["id"],"issue":k["issue"],"state":state,"text":K.CUSTOMER_TEXT[state],"created":k["created"],
                            "context":json.loads(ctx[0]) if ctx else {},
                            "question":{"id":q["id"],"template":q["template"],"text":K.QUESTIONS[q["template"]]} if q else None})
            return out

    def answer(self, device, customer, question, answer):
        answer = pick(answer, K.ANSWERS)
        with self.store.tx() as c:
            q = c.execute("SELECT * FROM cc_questions WHERE id=? AND device=? AND customer=?", (str(question), device, customer)).fetchone()
            if q is None:
                raise NotFound()
            if q["answer"] == answer:
                return
            if q["state"] != "open" or q["expires"] <= self.now:
                raise Refused("Die Rückfrage ist nicht mehr offen.")
            c.execute("UPDATE cc_questions SET answer=?,answered=?,state='answered' WHERE id=?", (answer, self.now, q["id"]))
            case = c.execute("SELECT * FROM cc_cases WHERE id=?", (q["case_id"],)).fetchone()
            self._log(c, case, "customer", None, "answer", "working", case["reseller"], question=q["template"], answer=answer)
            if case["status"] == "waiting_customer":
                self._move(c, case, "working")
            self._alert(c, case["reseller"] if case["level"] == 1 else 0, "answered", case["id"])

    # ---------- Hinweise ----------
    def alerts(self, reseller=None):
        audience = reseller or 0
        self._fresh()
        with self.store.tx() as c:
            rows = [dict(r) for r in c.execute("""SELECT id,kind,case_id,created FROM cc_alerts WHERE audience=? AND acknowledged=0
                                                  ORDER BY id DESC LIMIT 20""", (audience,))]
            unread = c.execute("SELECT COUNT(*) FROM cc_alerts WHERE audience=? AND acknowledged=0", (audience,)).fetchone()[0]
            pref = c.execute("SELECT quiet_from,quiet_to FROM cc_prefs WHERE audience=?", (audience,)).fetchone()
        return {"unread": unread, "latest": rows[0]["id"] if rows else 0, "quiet_from": pref[0] if pref else 22, "quiet_to": pref[1] if pref else 7}

    def set_quiet(self, reseller, start, end):
        if not all(type(v) is int and 0 <= v <= 23 for v in (start, end)):
            raise Refused("Bitte Stunden von 0 bis 23 wählen.")
        with self.store.tx() as c:
            c.execute("INSERT INTO cc_prefs VALUES(?,?,?) ON CONFLICT(audience) DO UPDATE SET quiet_from=excluded.quiet_from,quiet_to=excluded.quiet_to",
                      (reseller or 0, start, end))
