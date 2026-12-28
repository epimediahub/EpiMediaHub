"""EpiCare 2.0: bounded, consent-scoped incident journal and conservative correlation.

Store shares the EpiCare SQLite transaction and never trusts caller-supplied device IDs,
customer IDs, timestamps, role, provider hostname, arbitrary text or repair success.
Success is a distinct, same-correlation post-repair observation from the paired client.
"""
from __future__ import annotations
import hashlib, json, re, secrets
from urllib.parse import urlsplit

HEX = re.compile(r"[0-9a-f]{32}\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")
PROBLEMS = {
    "stream": {"stream_alternative", "none"},
    "decoder": {"player_compatibility", "none"},
    "memory": {"reduce_cache", "none"},
    "epg": {"refresh_epg", "none"},
    "vod": {"refresh_vod", "none"},
    "playlist": {"refresh_playlist", "none"},
    "network": {"retry_network", "none"},
    "vpn": {"vpn_reconnect", "none"},
    "provider": {"none"},
    "configuration": {"restore_good", "none"},
}
STAGES = {"detected", "started", "applied", "verified", "failed", "unresolved", "recovered"}
ACTION_KEYS = sorted({a for actions in PROBLEMS.values() for a in actions} - {"none"})
POLICY_KEYS = ["enabled", "auto_escalate"] + ACTION_KEYS
ISSUE_MAP = {"stream":"live_unavailable","decoder":"no_picture","memory":"app_error",
             "epg":"epg_wrong","vod":"vod_unavailable","playlist":"live_unavailable",
             "network":"live_unavailable","vpn":"vpn","provider":"live_unavailable","configuration":"app_error"}
MAX_REPORTS = 100
KEEP = 14 * 86400
WINDOW = 30 * 60
SCHEMA = """
CREATE TABLE IF NOT EXISTS intelligence_policy(name TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN(0,1)));
CREATE TABLE IF NOT EXISTS intelligence_episode(
 id TEXT PRIMARY KEY, device INTEGER NOT NULL, customer INTEGER NOT NULL, audience TEXT NOT NULL,
 problem TEXT NOT NULL, action TEXT NOT NULL, provider TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
 build INTEGER NOT NULL, stage_count INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS intel_device_t ON intelligence_episode(device,last_seen);
CREATE INDEX IF NOT EXISTS intel_provider_t ON intelligence_episode(provider,problem,last_seen,status);
CREATE TABLE IF NOT EXISTS intelligence_event(
 id TEXT PRIMARY KEY, episode TEXT NOT NULL, stage TEXT NOT NULL, device INTEGER NOT NULL, created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS intel_event_device ON intelligence_event(device,created);
CREATE TABLE IF NOT EXISTS intelligence_consent(
 device INTEGER PRIMARY KEY, customer INTEGER NOT NULL, audience TEXT NOT NULL, allowed INTEGER NOT NULL CHECK(allowed IN(0,1))
);
CREATE TABLE IF NOT EXISTS intelligence_escalation(
 episode TEXT PRIMARY KEY, created INTEGER NOT NULL, status TEXT NOT NULL, report_id TEXT
);
CREATE TABLE IF NOT EXISTS intelligence_incident(
 id TEXT PRIMARY KEY, provider TEXT NOT NULL, status TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS intel_incident_provider ON intelligence_incident(provider,status,last_seen);
"""
def require(value):
    if not value:
        raise ValueError("invalid or unavailable intelligence request")

def canonical_host(url):
    try:
        p = urlsplit(url)
        if p.scheme.lower() not in ("http", "https") or not p.hostname:
            return None
        return p.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError, AttributeError):
        return None

def digest_host(url):
    h = canonical_host(url)
    return hashlib.sha256(h.encode()).hexdigest() if h else ""

def authorized_provider(con, customer, candidate):
    """Match only the authenticated customer's managed configurations.
    A matching digest confirms membership, not that an outage is real.
    No credentials, full URLs or host names are returned or persisted."""
    if not candidate or not HASH.fullmatch(candidate):
        return ""
    # Do not silently widen scope when a deployment lacks the reviewed schema.
    for table, field in (("customers", "id"), ("customer_playlists", "customer_id")):
        try:
            rows = con.execute(f"SELECT config_json FROM {table} WHERE {field}=? LIMIT 200", (customer,))
            for row in rows:
                try:
                    cfg = json.loads(row[0] or "{}")
                except (TypeError, ValueError):
                    continue
                if isinstance(cfg, dict) and any(digest_host(cfg.get(k, "")) == candidate
                        for k in ("xtream_server", "playlist_url")):
                    return candidate
        except __import__("sqlite3").OperationalError:
            continue
    return ""

def validate(body):
    require(type(body) is dict and set(body) == {"id","episode","problem","action","stage","provider"})
    require(all(type(v) is str for v in body.values()))
    require(HEX.fullmatch(body["id"]) and HEX.fullmatch(body["episode"]))
    require(body["problem"] in PROBLEMS and body["action"] in PROBLEMS[body["problem"]])
    require(body["stage"] in STAGES and (body["provider"] == "" or HASH.fullmatch(body["provider"])))
    require(body["problem"] == "provider" or body["provider"] == "")
    require(body["action"] != "none" or body["stage"] in {"detected","unresolved","recovered"})
    return body

TRANSITIONS = {
    "detected": {"started","unresolved","recovered"},
    "started": {"applied","failed","unresolved"},
    "applied": {"verified","failed","unresolved"},
    "failed": {"recovered","unresolved"},
    "unresolved": {"recovered"},
    "verified": set(), "recovered": set(),
}

class Intelligence:
    def __init__(self, store, db, support):
        self.store, self.db, self.support = store, db, support
        self.last_prune = 0
        with store.tx() as c:
            # sqlite executescript commits implicit transactions; execute one
            # statement at a time under the existing EpiCare transaction.
            for stmt in SCHEMA.split(";"):
                if stmt.strip(): c.execute(stmt)
            c.executemany("INSERT OR IGNORE INTO intelligence_policy VALUES(?,0)", [(k,) for k in POLICY_KEYS])
    def _policy(self,c):
        return {r[0]: bool(r[1]) for r in c.execute("SELECT name,enabled FROM intelligence_policy") if r[0] in POLICY_KEYS}
    def policy(self, device, customer, audience):
        with self.store.tx() as c:
            state = self.store._device(c, device, customer)
            self.store._monitor_audience(c, device, audience)
            p = self._policy(c)
            telemetry = bool(state["consent"] and self.store._flag(c,"monitor") and p["enabled"])
            grant = c.execute("SELECT allowed FROM intelligence_consent WHERE device=? AND customer=? AND audience=?",
                              (device,customer,audience)).fetchone()
            return {"enabled":telemetry,"auto_escalate":bool(telemetry and p["auto_escalate"] and self.store._flag(c,"support") and grant and grant[0]),
                    "actions":{a: bool(p[a] and telemetry and self.store._flag(c,"self_heal")) for a in ACTION_KEYS}}
    def set_policy(self, values):
        require(type(values) is dict and set(values)==set(POLICY_KEYS) and all(type(v) is bool for v in values.values()))
        with self.store.tx() as c:
            c.executemany("UPDATE intelligence_policy SET enabled=? WHERE name=?", [(int(v),k) for k,v in values.items()])
            self.store._audit(c, "intelligence_policy", "global")
    def consent(self, device, customer, audience, allowed):
        require(type(allowed) is bool)
        with self.store.tx() as c:
            state=self.store._device(c,device,customer)
            self.store._monitor_audience(c,device,audience)
            require(not allowed or (state["consent"] and self.store._flag(c,"monitor")))
            c.execute("""INSERT INTO intelligence_consent VALUES(?,?,?,?)
              ON CONFLICT(device) DO UPDATE SET customer=excluded.customer,audience=excluded.audience,allowed=excluded.allowed""",
                      (device,customer,audience,int(allowed)))
            # Stop future automatic reports; already-created support cases
            # remain available to their current owner.
    def ingest(self, device, customer, audience, body):
        b=validate(body)
        now=self.store.clock()
        provider=""
        if b["provider"]:
            with self.db() as con:
                provider=authorized_provider(con,customer,b["provider"])
        with self.store.tx() as c:
            state=self.store._device(c,device,customer)
            self.store._monitor_audience(c,device,audience)
            p=self._policy(c)
            require(state["consent"] and self.store._flag(c,"monitor") and p["enabled"])
            prior=c.execute("SELECT episode,stage,device FROM intelligence_event WHERE id=?", (b["id"],)).fetchone()
            if prior:
                require(tuple(prior)==(b["episode"],b["stage"],device))
                existing=c.execute("SELECT customer,audience,problem,action,provider FROM intelligence_episode WHERE id=?", (b["episode"],)).fetchone()
                require(existing and tuple(existing)==(customer,audience,b["problem"],b["action"],provider))
                return {"ok":True,"duplicate":True}
            require(c.execute("SELECT COUNT(*) FROM intelligence_event WHERE device=? AND created>?",(device,now-86400)).fetchone()[0]<MAX_REPORTS)
            ep=c.execute("SELECT * FROM intelligence_episode WHERE id=?", (b["episode"],)).fetchone()
            if not ep:
                require(b["stage"]=="detected")
                c.execute("""INSERT INTO intelligence_episode(id,device,customer,audience,problem,action,provider,status,first_seen,last_seen,build)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(b["episode"],device,customer,audience,b["problem"],b["action"],provider,b["stage"],now,now,state["build"]))
            else:
                require((ep["device"],ep["customer"],ep["audience"],ep["problem"],ep["action"],ep["provider"])==
                        (device,customer,audience,b["problem"],b["action"],provider))
                require(b["stage"] in TRANSITIONS[ep["status"]] and ep["stage_count"] < 6 and now-ep["first_seen"]<=86400)
                if b["stage"]=="started":
                    require(p.get(b["action"],False) and self.store._flag(c,"self_heal"))
                # Applied and verified may arrive in the same authenticated batch.
                # A verified event is a separate client postcondition, not an acceptance.
                c.execute("UPDATE intelligence_episode SET status=?,last_seen=?,stage_count=stage_count+1 WHERE id=?",
                          (b["stage"],now,b["episode"]))
            c.execute("INSERT INTO intelligence_event VALUES(?,?,?,?,?)",(b["id"],b["episode"],b["stage"],device,now))
            if b["stage"] in {"failed","unresolved"} and p["auto_escalate"] and self.store._flag(c,"support"):
                grant=c.execute("SELECT allowed FROM intelligence_consent WHERE device=? AND customer=? AND audience=?",
                                (device,customer,audience)).fetchone()
                if grant and grant[0]:
                    old=c.execute("SELECT 1 FROM intelligence_escalation WHERE episode=?",(b["episode"],)).fetchone()
                    if not old:
                        # Reuse the existing report limit, incident grouping, alerts and
                        # Control Center first-level routing. No forged manual confirmation:
                        # only the current pairing's explicit auto-report grant reaches here.
                        rid=secrets.token_hex(16)
                        c.execute("SAVEPOINT intel_report")
                        try:
                            self.store._submit_report(c,device,customer,rid,ISSUE_MAP[b["problem"]],
                              {"platform":state["platform"],"version":state["version"],"build":state["build"]},now)
                            c.execute("INSERT INTO intelligence_escalation VALUES(?,?,'open',?)",(b["episode"],now,rid))
                        except ValueError:
                            c.execute("ROLLBACK TO intel_report")
                            # Still show the unresolved incident without inventing a ticket.
                            c.execute("INSERT INTO intelligence_escalation VALUES(?,?,'limited',NULL)",(b["episode"],now))
                        finally:
                            c.execute("RELEASE intel_report")
            if b["stage"] in {"verified","recovered"}:
                # Resolve only the machine-generated report, never a customer's
                # independent report or the entire shared provider incident.
                c.execute("UPDATE reports SET status='resolved' WHERE id IN (SELECT report_id FROM intelligence_escalation WHERE episode=?) AND device=? AND customer=?",(b["episode"],device,customer))
                c.execute("UPDATE intelligence_escalation SET status='resolved' WHERE episode=? AND status IN('open','limited')",(b["episode"],))
            if provider:
                self._correlate(c,provider,now)
            if now-self.last_prune>=3600:
                c.execute("DELETE FROM intelligence_event WHERE created<?",(now-KEEP,))
                c.execute("DELETE FROM intelligence_escalation WHERE episode IN (SELECT id FROM intelligence_episode WHERE last_seen<?)",(now-KEEP,))
                c.execute("DELETE FROM intelligence_episode WHERE last_seen<?",(now-KEEP,))
                c.execute("DELETE FROM intelligence_incident WHERE last_seen<?",(now-KEEP,))
                self.last_prune=now
        return {"ok":True}

    def _correlate(self,c,provider,now):
        # Multiple independent customers, each with a recent latest negative result.
        # Neither an offline device nor a missing EPG nor a general player error is provider evidence.
        negatives=c.execute("""SELECT COUNT(DISTINCT e.customer) FROM intelligence_episode e
            JOIN device_state d ON d.device=e.device AND d.customer=e.customer AND d.consent=1
            JOIN pairing_audience a ON a.device=e.device AND a.audience=e.audience
            WHERE e.provider=? AND e.problem='provider' AND e.last_seen>? AND e.status IN('detected','unresolved')""",(provider,now-WINDOW)).fetchone()[0]
        open_=c.execute("SELECT id,last_seen FROM intelligence_incident WHERE provider=? AND status='suspected' ORDER BY first_seen DESC LIMIT 1",(provider,)).fetchone()
        if negatives>=2:
            if open_:
                c.execute("UPDATE intelligence_incident SET last_seen=? WHERE id=?",(now,open_[0]))
            else:
                c.execute("INSERT INTO intelligence_incident VALUES(?,?,'suspected',?,?)",(secrets.token_hex(16),provider,now,now))
        elif open_:
            recovered=c.execute("""SELECT COUNT(DISTINCT e.customer) FROM intelligence_episode e
              JOIN device_state d ON d.device=e.device AND d.customer=e.customer AND d.consent=1
              JOIN pairing_audience a ON a.device=e.device AND a.audience=e.audience
              WHERE e.provider=? AND e.problem='provider' AND e.status='recovered' AND e.last_seen>?""",(provider,now-WINDOW)).fetchone()[0]
            if negatives==0 and recovered>=2:
                c.execute("UPDATE intelligence_incident SET status='observed_recovery',last_seen=? WHERE id=?",(now,open_[0]))

    def view(self, reseller=None):
        """Re-evaluate current device ownership for each row; stale grants never leak.
        Correlation global detail is admin-only. No raw provider digest exposed."""
        now=self.store.clock()
        with self.db() as con, self.store.tx() as c:
            rows=[]
            for row in c.execute("""SELECT e.id,e.device,e.customer,e.problem,e.action,e.status,e.first_seen,e.last_seen,e.provider,
                     x.status escalation,x.report_id FROM intelligence_episode e LEFT JOIN intelligence_escalation x ON x.episode=e.id
                     WHERE e.last_seen>? ORDER BY e.last_seen DESC LIMIT 2000""",(now-KEEP,)):
                route=self.support._route(c,con,row["device"])
                if route.customer!=row["customer"] or (reseller is not None and route.reseller!=reseller):
                    continue
                record=dict(row);record.pop("provider")
                record["reseller"]=route.reseller
                rows.append(record)
            stats={"devices":len({r["device"] for r in rows}),
                   "verified":sum(r["status"]=="verified" for r in rows),
                   "pending":sum(r["status"] in {"detected","started","applied"} for r in rows),
                   "escalated":sum(r["escalation"] in {"open","limited"} for r in rows)}
            incidents=[]
            if reseller is None:
                incidents=[dict(r) for r in c.execute("SELECT id,status,first_seen,last_seen FROM intelligence_incident WHERE last_seen>? ORDER BY last_seen DESC LIMIT 100",(now-KEEP,))]
            return {"rows":rows[:200],"stats":stats,"incidents":incidents,"policy":self._policy(c) if reseller is None else {}}
