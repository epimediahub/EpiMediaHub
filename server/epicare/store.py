"""EpiCare transport-independent store. All device/customer identifiers come from
verified provisioning authentication; never trust a device id from a JSON body.

This database is separate from provisioning. No provider URLs, content titles,
playlist credentials, free text, shell commands or arbitrary settings are accepted.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import secrets
import sqlite3
import time
from pathlib import Path

HEX = re.compile(r"[0-9a-f]{32}\Z")
VERSION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2,3}\Z")
PLATFORMS = {"fire_tv", "android_tv", "android_mobile", "other"}
ISSUES = {"picture_stutter", "no_picture", "no_audio", "av_sync", "live_unavailable",
          "epg_wrong", "vod_unavailable", "subtitle", "vpn", "app_error", "other", "setup", "device_swap"}
ERRORS = {"none", "offline", "dns", "timeout", "http_auth", "http_forbidden",
          "http_unavailable", "decoder", "buffering", "storage", "unknown"}
EVENTS = {"app_started", "app_crash", "playback_error", "smart_switch",
          "repair_ok", "repair_failed", "network_error", "playlist_error"}
FLAGS = {"support", "remote", "self_heal", "monitor", "manual_stream", "recovery",
         "setup", "trusted_helper", "staged_updates"}
CONFIG = {"senior": bool, "smart_stream": bool, "smart_on_demand": bool,
          "episcene": bool, "technical_lock": bool, "player_profile": str}
COMMANDS = {"diagnose", "refresh_playlist", "refresh_epg", "refresh_vod",
            "restore_good", "set_player_profile", "clear_owned_cache"}
COMMAND_PROFILES = {"auto", "compatibility", "low_memory"}
TERMINAL = {"success", "failed", "expired", "cancelled"}
REPORT_STATES = {"open", "working", "resolved"}
MAX_COMMAND_TTL = 24 * 3600
MAX_REPORTS_DAY = 12
MAX_EVENTS_DAY = 200

def require(test, message="invalid request"):
    if not test:
        raise ValueError(message)

def number(v, lo=1, hi=2_147_483_647):
    require(type(v) is int and lo <= v <= hi)
    return v

def choices(v, allowed):
    require(type(v) is str and v in allowed)
    return v

def key(v):
    require(type(v) is str and HEX.fullmatch(v) is not None)
    return v

def boolean(v):
    require(type(v) is bool)
    return v

def exact(body, required, optional=()):
    require(type(body) is dict and set(required) <= set(body) <= set(required) | set(optional))

def validate_diag(d):
    # Positive field allowlist, enumerations/numbers only; no free form model,
    # URL, token, channel title, logs, raw stack trace or playlist supplier ID.
    exact(d, (), ("platform", "version", "build", "free_mb", "network",
                  "error", "vpn", "smart_stream", "playback", "attempts"))
    out = {}
    for k,v in d.items():
        if k == "platform": out[k] = choices(v, PLATFORMS)
        elif k == "version":
            require(type(v) is str and VERSION.fullmatch(v) is not None)
            out[k] = v
        elif k == "build": out[k] = number(v)
        elif k == "free_mb": out[k] = number(v, 0, 10_000_000)
        elif k == "network": out[k] = choices(v, {"unknown", "offline", "wifi", "ethernet", "mobile"})
        elif k == "error": out[k] = choices(v, ERRORS)
        elif k in {"vpn", "smart_stream", "playback"}: out[k] = boolean(v)
        elif k == "attempts": out[k] = number(v, 0, 3)
    return out

def validate_config(body):
    exact(body, (), CONFIG.keys())
    out = {}
    for k,v in body.items():
        if CONFIG[k] is bool:
            out[k] = boolean(v)
        else:
            out[k] = choices(v, COMMAND_PROFILES)
    return out

def validate_command(action, params):
    choices(action, COMMANDS)
    if action == "set_player_profile":
        exact(params, {"profile"})
        return {"profile": choices(params["profile"], COMMAND_PROFILES)}
    exact(params, ())
    return {}

def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS flags(name TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));
CREATE TABLE IF NOT EXISTS device_state(device INTEGER PRIMARY KEY,
 customer INTEGER NOT NULL, consent INTEGER NOT NULL DEFAULT 0, checked INTEGER NOT NULL,
 build INTEGER NOT NULL, version TEXT NOT NULL, platform TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pairing_audience(device INTEGER PRIMARY KEY, audience TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS remote_permissions(device INTEGER PRIMARY KEY,
 customer INTEGER NOT NULL, audience TEXT NOT NULL, allowed INTEGER NOT NULL CHECK(allowed IN (0,1)), updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS config_ack(device INTEGER PRIMARY KEY, customer INTEGER NOT NULL,
 revision INTEGER NOT NULL, applied TEXT NOT NULL, status TEXT NOT NULL, checked INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS command_results(id TEXT PRIMARY KEY, diag TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS helper_codes(hash TEXT PRIMARY KEY, device INTEGER NOT NULL, customer INTEGER NOT NULL,
 audience TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS helper_device ON helper_codes(device,created);
CREATE TABLE IF NOT EXISTS configs(scope TEXT NOT NULL, scope_id INTEGER NOT NULL,
 revision INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(scope,scope_id));
CREATE TABLE IF NOT EXISTS config_history(scope TEXT NOT NULL, scope_id INTEGER NOT NULL,
 revision INTEGER NOT NULL, payload TEXT NOT NULL, created INTEGER NOT NULL,
 PRIMARY KEY(scope,scope_id,revision));
CREATE TABLE IF NOT EXISTS commands(id TEXT PRIMARY KEY, device INTEGER NOT NULL,
 action TEXT NOT NULL, params TEXT NOT NULL, status TEXT NOT NULL, created INTEGER NOT NULL,
 expires INTEGER NOT NULL, claimed INTEGER, finished INTEGER, result TEXT);
CREATE INDEX IF NOT EXISTS commands_device_status ON commands(device,status,expires);
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, device INTEGER NOT NULL, customer INTEGER NOT NULL,
 issue TEXT NOT NULL, created INTEGER NOT NULL, status TEXT NOT NULL, diag TEXT NOT NULL, incident TEXT);
CREATE INDEX IF NOT EXISTS reports_device_date ON reports(device,created);
CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
 status TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS incidents_fingerprint ON incidents(fingerprint,status,last_seen);
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, device INTEGER NOT NULL,
 event TEXT NOT NULL, error TEXT NOT NULL, created INTEGER NOT NULL, build INTEGER NOT NULL,
 platform TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_device_date ON events(device,created);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
 fingerprint TEXT NOT NULL, created INTEGER NOT NULL, acknowledged INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS alerts_recent ON alerts(kind,fingerprint,created);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, created INTEGER NOT NULL,
 actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL);
"""

class Store:
    def __init__(self, path, clock=None):
        self.path = str(Path(path))
        self.clock = clock or (lambda: int(time.time()))
        with self.tx() as c:
            c.executescript(SCHEMA)
            c.execute("INSERT OR IGNORE INTO meta VALUES('revision',0)")
            # An installed module does NOT execute existing campaigns or activate features.
            c.executemany("INSERT OR IGNORE INTO flags VALUES(?,0)", [(f,) for f in FLAGS])

    @contextlib.contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA busy_timeout=5000")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("BEGIN IMMEDIATE")
            yield c
            if c.in_transaction:
                c.commit()
        except BaseException:
            if c.in_transaction: c.rollback()
            raise
        finally:
            c.close()

    def _audit(self, c, action, target):
        c.execute("INSERT INTO audit(created,actor,action,target) VALUES(?,?,?,?)",
                  (self.clock(), "admin", action, str(target)))

    def _flag(self, c, name):
        return bool(c.execute("SELECT enabled FROM flags WHERE name=?", (name,)).fetchone()[0])

    def set_flag(self, name, enabled):
        choices(name, FLAGS)
        boolean(enabled)
        with self.tx() as c:
            c.execute("UPDATE flags SET enabled=? WHERE name=?", (int(enabled), name))
            if name == "remote" and not enabled:
                c.execute("UPDATE commands SET status='cancelled',finished=? WHERE status IN ('queued','claimed')",
                          (self.clock(),))
                c.execute("DELETE FROM config_ack")
            if name == "recovery" and not enabled:
                c.execute("UPDATE commands SET status='cancelled',finished=? WHERE action='restore_good' AND status IN ('queued','claimed')",(self.clock(),))
            if name in {"trusted_helper","support"} and not enabled:
                c.execute("UPDATE helper_codes SET used=1 WHERE used=0")
            self._audit(c, "flag_on" if enabled else "flag_off", name)

    def enroll(self, device, customer, body, aud=None):
        number(device); number(customer)
        exact(body, {"build","version","platform"})
        version = body["version"]
        require(type(version) is str and VERSION.fullmatch(version) is not None)
        build = number(body["build"])
        platform = choices(body["platform"], PLATFORMS)
        with self.tx() as c:
            prev = c.execute("SELECT customer FROM device_state WHERE device=?", (device,)).fetchone()
            if prev and prev[0] != customer:
                # A reassigned device cannot inherit pending commands, settings,
                # opt-in, or older customer's diagnostics.
                c.execute("DELETE FROM command_results WHERE id IN (SELECT id FROM commands WHERE device=?)",(device,))
                c.execute("DELETE FROM commands WHERE device=?", (device,))
                c.execute("DELETE FROM remote_permissions WHERE device=?", (device,))
                c.execute("DELETE FROM config_ack WHERE device=?", (device,))
                c.execute("DELETE FROM helper_codes WHERE device=?", (device,))
                c.execute("DELETE FROM configs WHERE scope='device' AND scope_id=?", (device,))
                c.execute("DELETE FROM config_history WHERE scope='device' AND scope_id=?", (device,))
                c.execute("DELETE FROM reports WHERE device=?", (device,))
                c.execute("DELETE FROM events WHERE device=?", (device,))
                c.execute("DELETE FROM device_state WHERE device=?", (device,))
                c.execute("DELETE FROM pairing_audience WHERE device=?", (device,))
            c.execute("""INSERT INTO device_state(device,customer,checked,build,version,platform)
                VALUES(?,?,?,?,?,?) ON CONFLICT(device) DO UPDATE SET checked=excluded.checked,
                build=excluded.build,version=excluded.version,platform=excluded.platform""",
                (device, customer, self.clock(), build, version, platform))
            if aud is not None:
                pairing=c.execute("SELECT audience FROM pairing_audience WHERE device=?",(device,)).fetchone()
                if not pairing or pairing[0]!=aud:
                    c.execute("UPDATE device_state SET consent=0 WHERE device=?",(device,))
                    c.execute("DELETE FROM events WHERE device=?",(device,))
                    c.execute("UPDATE helper_codes SET used=1 WHERE device=? AND audience<>?",(device,aud))
                    c.execute("INSERT INTO pairing_audience VALUES(?,?) ON CONFLICT(device) DO UPDATE SET audience=excluded.audience",(device,aud))
            grant=c.execute("SELECT audience FROM remote_permissions WHERE device=?",(device,)).fetchone()
            if aud is not None and grant and grant[0]!=aud:
                self._revoke_remote(c,device)
                c.execute("DELETE FROM remote_permissions WHERE device=?",(device,))
            return self._snapshot(c, device, customer,aud)

    def _remote_allowed(self,c,device,customer=None,aud=None):
        row=c.execute("SELECT customer,audience,allowed FROM remote_permissions WHERE device=?",(device,)).fetchone()
        return bool(row and row[2] and (customer is None or row[0]==customer) and (aud is None or row[1]==aud))

    def _revoke_remote(self,c,device):
        c.execute("UPDATE commands SET status='cancelled',finished=? WHERE device=? AND status IN ('queued','claimed')",(self.clock(),device))
        c.execute("DELETE FROM config_ack WHERE device=?",(device,))

    def permission(self,device,customer,allowed,aud):
        boolean(allowed)
        require(type(aud) is str and re.fullmatch(r"[a-f0-9]{64}",aud) is not None)
        with self.tx() as c:
            self._device(c,device,customer)
            if allowed: require(self._flag(c,"remote"),"remote disabled")
            prior=c.execute("SELECT audience,allowed FROM remote_permissions WHERE device=?",(device,)).fetchone()
            if not allowed or (prior and prior[0]!=aud): self._revoke_remote(c,device)
            c.execute("""INSERT INTO remote_permissions VALUES(?,?,?,?,?)
                         ON CONFLICT(device) DO UPDATE SET customer=excluded.customer,audience=excluded.audience,
                         allowed=excluded.allowed,updated=excluded.updated""",(device,customer,aud,int(allowed),self.clock()))
        return {"ok":True}

    def config_ack(self,device,customer,body,aud=None):
        exact(body,{"revision","applied"})
        revision=number(body["revision"],0)
        applied=body["applied"]
        require(type(applied) is list and len(applied)<=len(CONFIG) and all(type(k) is str and k in CONFIG for k in applied))
        require(len(set(applied))==len(applied))
        with self.tx() as c:
            self._device(c,device,customer)
            require(self._flag(c,"remote") and self._remote_allowed(c,device,customer,aud),"remote disabled")
            snap=self._snapshot(c,device,customer,aud)
            require(snap["revision"]==revision and set(applied)<=set(snap["config"]),"stale or invalid acknowledgement")
            status="applied" if set(applied)==set(snap["config"]) else "partial"
            c.execute("""INSERT INTO config_ack VALUES(?,?,?,?,?,?)
                         ON CONFLICT(device) DO UPDATE SET customer=excluded.customer,revision=excluded.revision,
                         applied=excluded.applied,status=excluded.status,checked=excluded.checked""",
                      (device,customer,revision,encode(sorted(applied)),status,self.clock()))
        return {"ok":True,"status":status}

    def _snapshot(self, c, device, customer,aud=None):
        flags = {r[0]: bool(r[1]) for r in c.execute("SELECT name,enabled FROM flags")}
        config = {}
        # Specific overrides broad; no config delivered while remote is disabled.
        permitted=self._remote_allowed(c,device,customer,aud)
        if flags.get("remote") and permitted:
            for scope, sid in (("global",0),("customer",customer),("device",device)):
                row = c.execute("SELECT payload FROM configs WHERE scope=? AND scope_id=?", (scope,sid)).fetchone()
                if row: config.update(json.loads(row[0]))
        return {"flags":flags, "config":config, "revision":c.execute(
            "SELECT v FROM meta WHERE k='revision'").fetchone()[0], "remote_allowed":permitted}

    def snapshot(self, device, customer,aud=None):
        with self.tx() as c:
            self._device(c, device, customer)
            return self._snapshot(c, device, customer,aud)

    def _device(self, c, device, customer=None):
        number(device)
        r = c.execute("SELECT * FROM device_state WHERE device=?", (device,)).fetchone()
        require(r is not None and (customer is None or r["customer"] == customer), "unknown device")
        return r

    def consent(self, device, customer, enabled,aud=None):
        boolean(enabled)
        with self.tx() as c:
            self._device(c, device, customer)
            self._monitor_audience(c,device,aud)
            c.execute("UPDATE device_state SET consent=? WHERE device=?", (int(enabled),device))
            if not enabled:
                c.execute("DELETE FROM events WHERE device=?", (device,))

    def _monitor_audience(self,c,device,aud):
        if aud is not None:
            row=c.execute("SELECT audience FROM pairing_audience WHERE device=?",(device,)).fetchone()
            require(row is not None and row[0]==aud,"new pairing requires hello")

    def set_config(self, scope, scope_id, values, confirmed=False):
        choices(scope, {"global","customer","device"})
        number(scope_id, 0)
        require((scope=="global") == (scope_id==0))
        require(scope=="device" or confirmed is True, "broad config requires confirmation")
        values = validate_config(values)
        with self.tx() as c:
            require(self._flag(c,"remote"), "remote disabled")
            if scope == "device": self._device(c,scope_id)
            if scope == "customer":
                require(c.execute("SELECT 1 FROM device_state WHERE customer=? LIMIT 1",(scope_id,)).fetchone() is not None)
            c.execute("UPDATE meta SET v=v+1 WHERE k='revision'")
            revision = c.execute("SELECT v FROM meta WHERE k='revision'").fetchone()[0]
            c.execute("""INSERT INTO configs VALUES(?,?,?,?) ON CONFLICT(scope,scope_id)
                         DO UPDATE SET revision=excluded.revision,payload=excluded.payload""",
                      (scope,scope_id,revision,encode(values)))
            c.execute("INSERT INTO config_history VALUES(?,?,?,?,?)",
                      (scope,scope_id,revision,encode(values),self.clock()))
            self._audit(c,"config",f"{scope}:{scope_id}:{revision}")
            return revision

    def rollback_config(self, scope, scope_id, revision, confirmed=False):
        with self.tx() as c:
            row = c.execute("SELECT payload FROM config_history WHERE scope=? AND scope_id=? AND revision=?",
                            (scope,scope_id,number(revision))).fetchone()
            require(row is not None, "revision not found")
            values=json.loads(row[0])
        return self.set_config(scope,scope_id,values,confirmed)

    def enqueue(self, device, action, params, ttl=3600):
        params = validate_command(action,params)
        ttl = number(ttl,60,MAX_COMMAND_TTL)
        now=self.clock()
        with self.tx() as c:
            self._device(c, device)
            require(self._flag(c,"remote") and self._remote_allowed(c,device), "remote disabled or no local consent")
            if action=="restore_good": require(self._flag(c,"recovery"),"recovery disabled")
            c.execute("UPDATE commands SET status='expired',finished=? WHERE device=? AND status IN ('queued','claimed') AND expires<=?",(now,device,now))
            require(c.execute("SELECT COUNT(*) FROM commands WHERE device=? AND status IN ('queued','claimed')",(device,)).fetchone()[0]<10, "too many pending commands")
            cid=secrets.token_hex(16)
            c.execute("INSERT INTO commands(id,device,action,params,status,created,expires) VALUES(?,?,?,?,?,?,?)",
                      (cid,device,action,encode(params),"queued",now,now+ttl))
            self._audit(c,"enqueue",cid)
            return cid

    def pending(self, device, customer,aud=None):
        now=self.clock()
        with self.tx() as c:
            self._device(c,device,customer)
            c.execute("UPDATE commands SET status='expired',finished=? WHERE device=? AND status IN ('queued','claimed') AND expires<=?",(now,device,now))
            if not self._flag(c,"remote") or not self._remote_allowed(c,device,customer,aud): return []
            rows=c.execute("SELECT id,action,params,expires FROM commands WHERE device=? AND status='queued' ORDER BY created,id LIMIT 3",(device,)).fetchall()
            return [{"id":r[0],"action":r[1],"params":json.loads(r[2]),"expires":r[3]} for r in rows]

    def claim(self, device, customer, cid,aud=None):
        key(cid); now=self.clock()
        with self.tx() as c:
            self._device(c,device,customer)
            require(self._flag(c,"remote") and self._remote_allowed(c,device,customer,aud),"remote disabled")
            # Atomically claim once, only matching device and fresh queued command.
            # A lost response fails closed; server never blindly retries destructive work.
            r = c.execute("""UPDATE commands SET status='claimed',claimed=? WHERE id=? AND device=?
                        AND status='queued' AND expires>?""",(now,cid,device,now))
            require(r.rowcount==1, "command unavailable")
            row=c.execute("SELECT action,params,expires FROM commands WHERE id=?",(cid,)).fetchone()
            return {"id":cid,"action":row[0],"params":json.loads(row[1]),"expires":row[2]}

    def complete(self, device, customer, cid, result, aud=None, diagnostic=None):
        key(cid); choices(result,{"success","failed"})
        now=self.clock()
        with self.tx() as c:
            self._device(c,device,customer)
            require(self._flag(c,"remote") and self._remote_allowed(c,device,customer,aud),"remote disabled")
            row=c.execute("SELECT status,action,expires FROM commands WHERE id=? AND device=?",(cid,device)).fetchone()
            require(row is not None,"command unavailable")
            if row[0]==result: return # idempotent retry
            require(row[0]=="claimed" and row[2]>now,"command unavailable")
            if diagnostic is not None:
                require(row[1]=="diagnose" and result=="success","diagnosis not permitted")
                c.execute("INSERT INTO command_results VALUES(?,?)",(cid,encode(validate_diag(diagnostic))))
            c.execute("UPDATE commands SET status=?,finished=?,result=? WHERE id=?",
                      (result,now,result,cid))

    def submit_report(self, device, customer, body):
        exact(body,{"id","issue","confirmed","diagnostic"})
        rid=key(body["id"]); issue=choices(body["issue"],ISSUES)
        require(body["confirmed"] is True,"confirmation required")
        diagnostic=validate_diag(body["diagnostic"])
        now=self.clock()
        with self.tx() as c:
            return self._submit_report(c,device,customer,rid,issue,diagnostic,now)

    def _submit_report(self,c,device,customer,rid,issue,diagnostic,now):
        state=self._device(c,device,customer)
        require(self._flag(c,"support"),"support disabled")
        prior=c.execute("SELECT device,status,issue,diag FROM reports WHERE id=?",(rid,)).fetchone()
        if prior:
            require(prior[0]==device and prior[2]==issue and prior[3]==encode(diagnostic),"report conflict")
            return {"id":rid,"status":prior[1]}
        require(c.execute("SELECT COUNT(*) FROM reports WHERE device=? AND created>?",(device,now-86400)).fetchone()[0]<MAX_REPORTS_DAY,"report limit")
        # Group *possible* common failures by issue + software/platform;
        # never claim a provider outage from this fingerprint.
        fingerprint=encode([issue,state["build"],state["platform"],diagnostic.get("error","unknown")])
        incident=c.execute("""SELECT id FROM incidents WHERE fingerprint=? AND status IN ('open','working')
            AND last_seen>? ORDER BY last_seen DESC LIMIT 1""",(fingerprint,now-1800)).fetchone()
        iid=incident[0] if incident else secrets.token_hex(16)
        if not incident:
            c.execute("INSERT INTO incidents VALUES(?,?,?,?,?)",(iid,fingerprint,"open",now,now))
        else:
            c.execute("UPDATE incidents SET last_seen=? WHERE id=?",(now,iid))
        c.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?,?)",
                  (rid,device,customer,issue,now,"open",encode(diagnostic),iid))
        if not incident:
            c.execute("INSERT INTO alerts(kind,fingerprint,created) VALUES('report',?,?)",(iid,now))
        return {"id":rid,"status":"open"}

    @staticmethod
    def _code_hash(code):
        require(type(code) is str)
        normalized=code.strip().lower().replace("-","")
        require(re.fullmatch(r"[a-f0-9]{24}",normalized) is not None,"invalid code")
        return hashlib.sha256(normalized.encode("ascii")).hexdigest()

    def issue_helper(self,device,customer,aud,confirmed):
        require(confirmed is True)
        require(type(aud) is str and re.fullmatch(r"[a-f0-9]{64}",aud) is not None)
        now=self.clock()
        code=secrets.token_hex(12)
        with self.tx() as c:
            self._device(c,device,customer)
            require(self._flag(c,"trusted_helper") and self._flag(c,"support"),"helper disabled")
            require(c.execute("SELECT COUNT(*) FROM helper_codes WHERE device=? AND created>?",(device,now-86400)).fetchone()[0]<4,"code limit")
            c.execute("UPDATE helper_codes SET used=1 WHERE device=? AND used=0",(device,))
            c.execute("INSERT INTO helper_codes VALUES(?,?,?,?,?,?,0)",(self._code_hash(code),device,customer,aud,now,now+900))
        return {"code":code,"expires":now+900}

    def revoke_helper(self,device,customer):
        with self.tx() as c:
            self._device(c,device,customer)
            c.execute("UPDATE helper_codes SET used=1 WHERE device=? AND used=0",(device,))
        return {"ok":True}

    def helper_scope(self,code):
        h=self._code_hash(code);now=self.clock()
        with self.tx() as c:
            require(self._flag(c,"trusted_helper") and self._flag(c,"support"),"helper disabled")
            row=c.execute("SELECT device,customer,audience FROM helper_codes WHERE hash=? AND used=0 AND expires>?",(h,now)).fetchone()
            require(row is not None,"code unavailable")
            return tuple(row)

    def use_helper(self,code,scope,issue,confirmed):
        h=self._code_hash(code);now=self.clock()
        choices(issue,ISSUES);require(confirmed is True)
        with self.tx() as c:
            require(self._flag(c,"trusted_helper") and self._flag(c,"support"),"helper disabled")
            row=c.execute("SELECT device,customer,audience FROM helper_codes WHERE hash=? AND used=0 AND expires>?",(h,now)).fetchone()
            require(row is not None and tuple(row)==tuple(scope),"code unavailable")
            dev,customer,_=row
            result=self._submit_report(c,dev,customer,secrets.token_hex(16),issue,{},now)
            c.execute("UPDATE helper_codes SET used=1 WHERE hash=?",(h,))
            return result

    def reports(self, device, customer):
        with self.tx() as c:
            self._device(c,device,customer)
            return [dict(r) for r in c.execute(
                "SELECT id,issue,status,created FROM reports WHERE device=? ORDER BY created DESC LIMIT 30",(device,))]

    def resolve(self, incident, status):
        key(incident); choices(status,REPORT_STATES)
        with self.tx() as c:
            row=c.execute("UPDATE incidents SET status=? WHERE id=?",(status,incident))
            require(row.rowcount==1,"incident not found")
            c.execute("UPDATE reports SET status=? WHERE incident=?",(status,incident))
            self._audit(c,"incident_"+status,incident)

    def event(self, device, customer, body,aud=None):
        exact(body,{"id","event","error"})
        eid=key(body["id"])
        event=choices(body["event"],EVENTS); error=choices(body["error"],ERRORS); now=self.clock()
        with self.tx() as c:
            state=self._device(c,device,customer)
            self._monitor_audience(c,device,aud)
            require(state["consent"] and self._flag(c,"monitor"),"telemetry disabled")
            prior=c.execute("SELECT device,event,error FROM events WHERE id=?",(eid,)).fetchone()
            if prior:
                require(tuple(prior)==(device,event,error),"event conflict"); return
            require(c.execute("SELECT COUNT(*) FROM events WHERE device=? AND created>?",(device,now-86400)).fetchone()[0]<MAX_EVENTS_DAY,"event limit")
            c.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?)",(eid,device,event,error,now,state["build"],state["platform"]))
            if event in {"playback_error","network_error","playlist_error","repair_failed","app_crash"}:
                fp=encode([event,error,state["build"],state["platform"]])
                cluster=c.execute("""SELECT COUNT(*) n,COUNT(DISTINCT device) devices FROM events
                    WHERE event=? AND error=? AND build=? AND platform=? AND created>?""",
                    (event,error,state["build"],state["platform"],now-1800)).fetchone()
                if cluster["n"]>=3 and cluster["devices"]>=2 and not c.execute(
                    "SELECT 1 FROM alerts WHERE kind='cluster' AND fingerprint=? AND created>? LIMIT 1",(fp,now-3600)).fetchone():
                    c.execute("INSERT INTO alerts(kind,fingerprint,created) VALUES('cluster',?,?)",(fp,now))


    def alerts(self):
        with self.tx() as c:
            count=c.execute("SELECT COUNT(*) FROM alerts WHERE acknowledged=0").fetchone()[0]
            recent=[dict(r) for r in c.execute("SELECT id,kind,created,acknowledged FROM alerts ORDER BY id DESC LIMIT 50")]
            return {"unread":count,"recent":recent}
    def acknowledge_alert(self, alert_id):
        number(alert_id)
        with self.tx() as c:
            c.execute("UPDATE alerts SET acknowledged=1 WHERE id=?",(alert_id,))
    def summary(self, days=1):
        number(days,1,7)
        since=self.clock()-days*86400
        with self.tx() as c:
            events=[dict(r) for r in c.execute("""SELECT event,COUNT(*) n,COUNT(DISTINCT device) devices FROM events
                WHERE created>? GROUP BY event ORDER BY event""",(since,))]
            clusters=[dict(r) for r in c.execute("""SELECT event,error,build,platform,COUNT(*) n,COUNT(DISTINCT device) devices
                FROM events WHERE created>? AND event IN ('playback_error','network_error','playlist_error','repair_failed','app_crash')
                GROUP BY event,error,build,platform HAVING COUNT(*)>=3 AND COUNT(DISTINCT device)>=2
                ORDER BY devices DESC,n DESC LIMIT 50""",(since,))]
            issues=[dict(r) for r in c.execute("SELECT issue,COUNT(*) n,COUNT(DISTINCT customer) customers FROM reports WHERE created>? GROUP BY issue",(since,))]
            commands=[dict(r) for r in c.execute("SELECT status,COUNT(*) n FROM commands WHERE created>? GROUP BY status",(since,))]
            incidents=[dict(r) for r in c.execute("""SELECT i.id,i.status,i.first_seen,i.last_seen,
                COUNT(r.id) reports,COUNT(DISTINCT r.customer) customers FROM incidents i JOIN reports r ON r.incident=i.id
                WHERE i.last_seen>? GROUP BY i.id ORDER BY customers DESC,i.last_seen DESC LIMIT 100""",(since,))]
            return {"days":days,"events":events,"issues":issues,"commands":commands,"incidents":incidents,"clusters":clusters}

    def prune(self):
        now=self.clock()
        with self.tx() as c:
            c.execute("DELETE FROM events WHERE created<?",(now-14*86400,))
            c.execute("DELETE FROM alerts WHERE created<?",(now-90*86400,))
            c.execute("DELETE FROM helper_codes WHERE expires<?",(now-86400,))
            c.execute("DELETE FROM reports WHERE status='resolved' AND created<?",(now-90*86400,))
            c.execute("DELETE FROM commands WHERE status IN ('success','failed','expired','cancelled') AND created<?",(now-90*86400,))
            c.execute("DELETE FROM command_results WHERE id NOT IN (SELECT id FROM commands)")
            c.execute("DELETE FROM incidents WHERE status='resolved' AND last_seen<? AND NOT EXISTS(SELECT 1 FROM reports WHERE incident=incidents.id)",(now-90*86400,))
