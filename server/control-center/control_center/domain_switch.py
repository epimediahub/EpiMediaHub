"""Admin-only, transactional exact-host replacement of managed playlist URLs.
Never fetch provider URLs; credentials never leave the existing provisioning DB.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import secrets
from datetime import datetime, timezone
from urllib.parse import urlsplit
from flask import abort, flash, redirect, render_template, request, session

FIELDS=("playlist_url","xtream_server","epg_url")
TABLES=("customer_playlists","customers")
HEX=re.compile(r"[a-f0-9]{32}\Z")
LABEL=re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
UNASSIGNED="__EPIMEDIAHUB_UNASSIGNED__"
SCHEMA="""
CREATE TABLE IF NOT EXISTS cc_domain_runs(
 id TEXT PRIMARY KEY, old_host TEXT NOT NULL, new_host TEXT NOT NULL,
 created INTEGER NOT NULL, customers INTEGER NOT NULL, devices INTEGER NOT NULL,
 records INTEGER NOT NULL, rolled_back INTEGER);
CREATE TABLE IF NOT EXISTS cc_domain_rows(
 run TEXT NOT NULL, tab TEXT NOT NULL CHECK(tab IN ('customer_playlists','customers')),
 row_id INTEGER NOT NULL, customer INTEGER NOT NULL, changed TEXT NOT NULL,
 before_hash TEXT NOT NULL, after_hash TEXT NOT NULL,
 PRIMARY KEY(run,tab,row_id));
"""

class Refused(ValueError):pass

def sha(s):return hashlib.sha256(s.encode("utf-8")).hexdigest()
def now():return int(datetime.now(timezone.utc).timestamp())
def iso():return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
def encode(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=True)

def hostname(value):
    if not isinstance(value,str):raise Refused("Bitte eine Domain eingeben.")
    value=value.strip().rstrip(".")
    try:
        # FQDN only: never accept a username, password, path, port or query.
        if "://" in value:
            u=urlsplit(value)
            if u.scheme not in ("http","https") or u.username is not None or u.password is not None or u.port is not None or u.path not in ("","/") or u.query or u.fragment:
                raise ValueError()
            value=u.hostname or ""
        if any(c in value for c in "/\\@:#?[]") or any(c.isspace() for c in value):raise ValueError()
        result=value.encode("idna").decode("ascii").lower().rstrip(".")
        labels=result.split(".")
        if len(result)>253 or len(labels)<2 or not all(LABEL.fullmatch(s) for s in labels):raise ValueError()
        try:ipaddress.ip_address(result)
        except ValueError:pass
        else:raise ValueError()
        if labels[-1] in {"localhost","local","internal"}:raise ValueError()
        return result
    except (UnicodeError,ValueError):
        raise Refused("Nur die Domain eingeben (z. B. server.example.com), ohne Port, Zugangsdaten oder URL-Pfad.") from None

def replace_host(value,old,new):
    """Replace precisely the authority hostname, preserving every other byte."""
    if not isinstance(value,str) or not re.match(r"(?i)^https?://",value) or any(ord(c)<32 for c in value):
        return value,None
    try:
        parsed=urlsplit(value)
        if parsed.scheme not in ("http","https") or hostname(parsed.hostname or "")!=old:return value,None
        # Reject malformed authority/ports; use raw authority rather than
        # urlunsplit (which may normalize separators, path or query).
        _=parsed.port
        start=value.index("://")+3
        authority=parsed.netloc
        if not authority or value[start:start+len(authority)]!=authority:return value,None
        prefix,sep,hostport=authority.rpartition("@")
        if not sep:hostport=authority
        raw_host,colon,port=hostport.partition(":")
        if colon and (not port or not port.isdecimal()):return value,None
        if hostname(raw_host)!=old:return value,None
        index=start+(len(prefix)+1 if sep else 0)
        return value[:index]+new+value[index+len(raw_host):],raw_host
    except (ValueError,TypeError):
        return value,None

def scan(con,old,new):
    entries=[];names={}
    # Current customer playlists (including disabled ones that could be
    # reenabled), plus legacy top-level config. Historical device_playlists
    # and analysis/playback caches are intentionally not rewritten.
    for tab in TABLES:
        if tab=="customer_playlists":
            query="""SELECT p.id,p.customer_id customer,p.config_json,c.name customer_name,p.name
              FROM customer_playlists p JOIN customers c ON c.id=p.customer_id WHERE c.name<>? ORDER BY p.id"""
        else:
            query="""SELECT id,id customer,config_json,name customer_name,'Legacy-Konfiguration' name
              FROM customers WHERE name<>? ORDER BY id"""
        for row in con.execute(query,(UNASSIGNED,)):
            raw=row["config_json"] or "{}"
            try:cfg=json.loads(raw)
            except (TypeError,ValueError):continue
            if type(cfg) is not dict:continue
            changed={}
            for key in FIELDS:
                value=cfg.get(key)
                updated,original=replace_host(value,old,new)
                if original is not None:
                    changed[key]={"host":original,"before":sha(value),"after":sha(updated)}
                    cfg[key]=updated
            if changed:
                entries.append(dict(tab=tab,id=row["id"],customer=row["customer"],label=row["name"],
                    raw_hash=sha(raw),new_hash=sha(encode(cfg)),config=cfg,fields=changed))
                names[row["customer"]]=row["customer_name"]
    ids=sorted(names)
    devices=sum(con.execute("SELECT COUNT(*) FROM devices WHERE customer_id=? AND enabled=1",(i,)).fetchone()[0] for i in ids)
    fingerprint=sha(encode([old,new,[[e["tab"],e["id"],e["customer"],e["raw_hash"],e["fields"]] for e in entries],ids,devices]))
    return {"entries":entries,"customers":len(ids),"devices":devices,"records":len(entries),
            "playlists":sum(e["tab"]=="customer_playlists" for e in entries),"names":[names[i] for i in ids],
            "digest":fingerprint}

def counts(plan):
    return {k:plan[k] for k in ("customers","devices","records","playlists","names","digest")}

def pair(old,new):
    old,new=hostname(old),hostname(new)
    if old==new:raise Refused("Alte und neue Domain müssen unterschiedlich sein.")
    return old,new

class DomainSwitch:
    def __init__(self,db):
        self.db=db
        with db() as c:
            for stmt in SCHEMA.split(";"):
                if stmt.strip():c.execute(stmt)
    def preview(self,old,new):
        old,new=pair(old,new)
        with self.db() as c:
            c.execute("BEGIN")
            return old,new,counts(scan(c,old,new))
    def apply(self,old,new,digest):
        from receiver_sync import bump_customer_devices
        from dashboard_v080 import _audit
        old,new=pair(old,new)
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            p=scan(c,old,new)
            if not secrets.compare_digest(p["digest"],str(digest)):
                raise Refused("Die Daten oder Gerätezahlen wurden geändert. Bitte erneut prüfen.")
            if not p["entries"]:raise Refused("Keine betroffenen Dashboard-Playlists gefunden.")
            rid=secrets.token_hex(16)
            for e in p["entries"]:
                cfg=encode(e["config"])
                if e["tab"]=="customer_playlists":
                    c.execute("UPDATE customer_playlists SET config_json=?,updated_at=? WHERE id=?",(cfg,iso(),e["id"]))
                else:
                    # No old token-bearing URLs copied to a new audit table.
                    c.execute("UPDATE customers SET config_json=?,config_version=config_version+1 WHERE id=?",(cfg,e["id"]))
                c.execute("INSERT INTO cc_domain_rows VALUES(?,?,?,?,?,?,?)",
                          (rid,e["tab"],e["id"],e["customer"],encode(e["fields"]),e["raw_hash"],e["new_hash"]))
            for customer in sorted({e["customer"] for e in p["entries"]}):
                bump_customer_devices(c,customer)
            c.execute("INSERT INTO cc_domain_runs VALUES(?,?,?,?,?,?,?,NULL)",(rid,old,new,now(),p["customers"],p["devices"],p["records"]))
            _audit(c,"admin",None,"domain_switch","customer_playlists",None,run=rid,old_host=old,new_host=new,customers=p["customers"],devices=p["devices"])
            return counts(p)
    def history(self):
        with self.db() as c:
            return [dict(r) for r in c.execute("SELECT * FROM cc_domain_runs ORDER BY created DESC,id DESC LIMIT 50")]
    def rollback(self,rid):
        from receiver_sync import bump_customer_devices
        from dashboard_v080 import _audit
        if not isinstance(rid,str) or not HEX.fullmatch(rid):raise Refused("Ungültige Umstellung.")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            run=c.execute("SELECT * FROM cc_domain_runs WHERE id=? AND rolled_back IS NULL",(rid,)).fetchone()
            if run is None:raise Refused("Umstellung wurde bereits zurückgenommen oder fehlt.")
            rows=c.execute("SELECT * FROM cc_domain_rows WHERE run=?",(rid,)).fetchall()
            todo=[]
            for e in rows:
                tab=e["tab"]
                if tab not in TABLES:raise Refused("Unbekannter Datensatz.")
                query="SELECT id,config_json,customer_id customer FROM customer_playlists WHERE id=?" if tab=="customer_playlists" else "SELECT id,config_json,id customer FROM customers WHERE id=?"
                row=c.execute(query,(e["row_id"],)).fetchone()
                if row is None or row["customer"]!=e["customer"] or sha(row["config_json"] or "{}")!=e["after_hash"]:
                    raise Refused("Mindestens eine Playlist wurde inzwischen geändert oder entfernt. Kein automatischer Rückbau; bitte einzeln prüfen.")
                cfg=json.loads(row["config_json"])
                for key,meta in json.loads(e["changed"]).items():
                    if key not in FIELDS or sha(cfg.get(key,""))!=meta["after"]:raise Refused("Playlist geändert.")
                    v,orig=replace_host(cfg[key],run["new_host"],meta["host"])
                    if orig is None or sha(v)!=meta["before"]:raise Refused("Rückbau nicht eindeutig.")
                    cfg[key]=v
                todo.append((tab,encode(cfg),e["row_id"],e["customer"]))
            for tab,cfg,id,cust in todo:
                if tab=="customer_playlists":
                    c.execute("UPDATE customer_playlists SET config_json=?,updated_at=? WHERE id=?",(cfg,iso(),id))
                else:c.execute("UPDATE customers SET config_json=?,config_version=config_version+1 WHERE id=?",(cfg,id))
            for cust in sorted({t[3] for t in todo}):bump_customer_devices(c,cust)
            c.execute("UPDATE cc_domain_runs SET rolled_back=? WHERE id=?",(now(),rid))
            _audit(c,"admin",None,"domain_rollback","customer_playlists",None,run=rid)
            return len(todo)

def install_domain_switch(app,db):
    from app import web_auth
    migration=DomainSwitch(db)
    app.extensions["control_center_domains"]=migration
    @app.route("/admin/domainwechsel",methods=["GET","POST"])
    def cc_domain_switch():
        denied=web_auth()
        if denied:return denied
        p=None;old="";new=""
        if request.method=="POST":
            try:
                action=request.form.get("action")
                if action=="preview":
                    old,new,p=migration.preview(request.form.get("old",""),request.form.get("new",""))
                    session["cc_domain_preview"]={"old":old,"new":new,"digest":p["digest"],"until":now()+600}
                elif action=="apply":
                    approved=session.pop("cc_domain_preview",None)
                    if not approved or approved.get("until",0)<now() or request.form.get("confirm")!="yes" or request.form.get("digest")!=approved.get("digest"):
                        raise Refused("Bitte die Umstellung zuerst prüfen und bestätigen.")
                    result=migration.apply(approved["old"],approved["new"],approved["digest"])
                    flash(f"Domain umgestellt: {result['customers']} Kunden, {result['devices']} Geräte zur Synchronisierung vorgemerkt.","success")
                    return redirect(request.path,code=303)
                elif action=="rollback" and request.form.get("confirm")=="yes":
                    migration.rollback(request.form.get("id",""));flash("Domain-Umstellung zurückgenommen.","success")
                    return redirect(request.path,code=303)
                else:raise Refused("Bitte eine Aktion auswählen.")
            except Refused as e:flash(str(e),"error")
        return render_template("cc/domain_switch.html",old=old,new=new,preview=p,rows=migration.history())
