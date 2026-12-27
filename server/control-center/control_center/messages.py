"""Private reseller conversations and explicit, device-bound service notices."""
from __future__ import annotations

import json
import re
import secrets
from flask import abort, flash, jsonify, redirect, render_template, request
from .support_store import clean_note, Refused, NotFound
from .routing import UNASSIGNED

ANDROID = ("android","androidtv","android_tv","firetv","fire_tv","android-mobile","android_mobile")
HEX = re.compile(r"[a-f0-9]{32}\Z")
MIN_BUILD = 2101
HOURS = {1, 6, 24, 72, 168}
SCHEMA = """
CREATE TABLE IF NOT EXISTS cc_messages(
 id INTEGER PRIMARY KEY AUTOINCREMENT, reseller INTEGER NOT NULL,
 sender TEXT NOT NULL CHECK(sender IN ('admin','reseller')), body TEXT NOT NULL,
 created INTEGER NOT NULL, read_at INTEGER);
CREATE INDEX IF NOT EXISTS cc_messages_thread ON cc_messages(reseller,id);
CREATE INDEX IF NOT EXISTS cc_messages_unread ON cc_messages(sender,reseller,read_at);
CREATE TABLE IF NOT EXISTS cc_notices(
 id TEXT PRIMARY KEY, reseller INTEGER, title TEXT NOT NULL, body TEXT NOT NULL,
 mode TEXT NOT NULL CHECK(mode IN ('normal','interrupt')), scope TEXT NOT NULL,
 created INTEGER NOT NULL, expires INTEGER NOT NULL, revoked INTEGER);
CREATE TABLE IF NOT EXISTS cc_notice_devices(
 notice TEXT NOT NULL, device INTEGER NOT NULL, customer INTEGER NOT NULL,
 audience TEXT NOT NULL, offered INTEGER, acknowledged INTEGER,
 PRIMARY KEY(notice,device));
CREATE INDEX IF NOT EXISTS cc_notice_by_device ON cc_notice_devices(device,customer,audience);
"""

def bounded_text(value, limit):
    if not isinstance(value, str): raise Refused("Ungültiger Text.")
    if any(ord(x)<32 and x not in "\r\n\t" for x in value):raise Refused("Ungültige Steuerzeichen.")
    text=clean_note(value,limit)
    if not text:raise Refused("Bitte Text eingeben.")
    return text

class Messages:
    def __init__(self,store,db,support):
        self.store,self.db,self.support=store,db,support
        with store.tx() as c:
            for stmt in SCHEMA.split(";"):
                if stmt.strip():c.execute(stmt)
    @property
    def now(self):return self.store.clock()
    def _active(self,con,rid):
        row=con.execute("SELECT id,name FROM resellers WHERE id=? AND enabled=1",(rid,)).fetchone()
        if row is None:raise NotFound()
        return row
    def prune(self,c):
        # Keep active notices and bounded history. No customer data is sent remotely.
        c.execute("DELETE FROM cc_messages WHERE created<?",(self.now-90*86400,))
        c.execute("DELETE FROM cc_notice_devices WHERE notice IN (SELECT id FROM cc_notices WHERE expires<?)",(self.now-90*86400,))
        c.execute("DELETE FROM cc_notices WHERE expires<?",(self.now-90*86400,))
    def unread(self,reseller=None):
        with self.store.tx() as c:
            if reseller is None:
                return c.execute("SELECT COUNT(*) FROM cc_messages WHERE sender='reseller' AND read_at IS NULL").fetchone()[0]
            return c.execute("SELECT COUNT(*) FROM cc_messages WHERE reseller=? AND sender='admin' AND read_at IS NULL",(reseller,)).fetchone()[0]
    def threads(self):
        with self.db() as con, self.store.tx() as c:
            self.prune(c)
            rows=[]
            for r in con.execute("SELECT id,name,enabled FROM resellers ORDER BY name,id"):
                latest=c.execute("SELECT body,created FROM cc_messages WHERE reseller=? ORDER BY id DESC LIMIT 1",(r["id"],)).fetchone()
                count=c.execute("SELECT COUNT(*) FROM cc_messages WHERE reseller=? AND sender='reseller' AND read_at IS NULL",(r["id"],)).fetchone()[0]
                rows.append(dict(r,latest=dict(latest) if latest else None,unread=count))
            return sorted(rows,key=lambda r:(-r["unread"],-(r["latest"] or {}).get("created",0),r["name"].casefold()))
    def thread(self,reseller,actor):
        if actor is not None and actor!=reseller:raise NotFound()
        with self.db() as con,self.store.tx() as c:
            row=con.execute("SELECT id,name,enabled FROM resellers WHERE id=?",(reseller,)).fetchone()
            if row is None or (actor is not None and not row["enabled"]):raise NotFound()
            other="admin" if actor is not None else "reseller"
            c.execute("UPDATE cc_messages SET read_at=? WHERE reseller=? AND sender=? AND read_at IS NULL",(self.now,reseller,other))
            rows=[dict(r) for r in c.execute("SELECT * FROM cc_messages WHERE reseller=? ORDER BY id DESC LIMIT 100",(reseller,))]
            return dict(row),list(reversed(rows))
    def send(self,reseller,actor,text):
        if actor is not None and actor!=reseller:raise NotFound()
        text=bounded_text(text,1000);sender="admin" if actor is None else "reseller"
        with self.db() as con,self.store.tx() as c:
            self._active(con,reseller)
            if c.execute("SELECT COUNT(*) FROM cc_messages WHERE reseller=? AND sender=? AND created>?",(reseller,sender,self.now-60)).fetchone()[0]>=15:
                raise Refused("Zu viele Nachrichten. Bitte kurz warten.")
            c.execute("INSERT INTO cc_messages(reseller,sender,body,created) VALUES(?,?,?,?)",(reseller,sender,text,self.now))
    def _targets(self,con,c,actor,scope,target):
        if scope not in {"all","customer","device","reseller"}:raise Refused("Empfänger auswählen.")
        if actor is not None and scope=="reseller":raise Refused("Nur Administratoren können Reseller-Gruppen auswählen.")
        q="""SELECT d.id,d.customer_id,d.session_token_hash,c.name,d.display_name
             FROM devices d JOIN customers c ON c.id=d.customer_id WHERE d.enabled=1 AND c.enabled=1
             AND c.name<>? AND lower(d.platform) IN (?,?,?,?,?,?,?)"""
        params=[UNASSIGNED,*ANDROID]
        if actor is not None:
            self._active(con,actor);q+=" AND c.reseller_id=?";params.append(actor)
        if scope!="all":
            if type(target) is not int or target<1:raise Refused("Empfänger auswählen.")
            q+=" AND "+{"customer":"c.id","device":"d.id","reseller":"c.reseller_id"}[scope]+"=?";params.append(target)
        rows=[dict(r) for r in con.execute(q+" ORDER BY d.id LIMIT 10001",params)]
        if actor is not None:
            rows=[r for r in rows if self.support._route(c,con,r["id"]).reseller==actor]
        if len(rows)>10000:raise Refused("Zu viele Geräte. Bitte kleinere Gruppe wählen.")
        return [r for r in rows if isinstance(r["session_token_hash"],str) and re.fullmatch(r"[a-f0-9]{64}",r["session_token_hash"])]
    def choices(self,actor):
        with self.db() as con,self.store.tx() as c:
            rows=self._targets(con,c,actor,"all",0)
            customers={r["customer_id"]:r["name"] for r in rows}
            resellers=[dict(r) for r in con.execute("SELECT id,name FROM resellers WHERE enabled=1 ORDER BY name")] if actor is None else []
            return customers,[{k:v for k,v in r.items() if k!="session_token_hash"} for r in rows],resellers
    def preview(self,actor,scope,target):
        with self.db() as con,self.store.tx() as c:
            r=self._targets(con,c,actor,scope,target)
            return {"devices":len(r),"customers":len({k["customer_id"] for k in r})}
    def notice(self,actor,scope,target,title,body,mode,hours,confirmed):
        title=bounded_text(title,80);body=bounded_text(body,600)
        if mode not in {"normal","interrupt"} or hours not in HOURS or confirmed!="yes":raise Refused("Bitte Versand ausdrücklich bestätigen.")
        if actor is not None and mode!="normal":raise Refused("Sofortige Unterbrechungen sind nur Administratoren gestattet.")
        with self.db() as con,self.store.tx() as c:
            rows=self._targets(con,c,actor,scope,target)
            if not rows:raise Refused("Keine berechtigten aktiven Geräte ausgewählt.")
            # Rate-limit broadcast and interruptions. No action repeats automatically.
            recent=c.execute("SELECT COUNT(*) FROM cc_notices WHERE reseller IS ? AND created>?",(actor,self.now-3600)).fetchone()[0]
            if recent>=(20 if actor is None else 5):raise Refused("Zu viele Mitteilungen. Bitte später erneut versuchen.")
            if mode=="interrupt" and c.execute("SELECT COUNT(*) FROM cc_notices WHERE mode='interrupt' AND created>?",(self.now-3600,)).fetchone()[0]>=3:
                raise Refused("Maximal drei sofortige Mitteilungen pro Stunde.")
            nid=secrets.token_hex(16)
            c.execute("INSERT INTO cc_notices(id,reseller,title,body,mode,scope,created,expires) VALUES(?,?,?,?,?,?,?,?)",
                      (nid,actor,title,body,mode,scope,self.now,self.now+hours*3600))
            c.executemany("INSERT INTO cc_notice_devices(notice,device,customer,audience) VALUES(?,?,?,?)",
                          [(nid,r["id"],r["customer_id"],r["session_token_hash"]) for r in rows])
            return len(rows)
    def history(self,actor):
        with self.store.tx() as c:
            self.prune(c)
            return [dict(r) for r in c.execute("""SELECT n.*,COUNT(d.device) targets,COUNT(d.offered) offered,
                  COUNT(d.acknowledged) acknowledged FROM cc_notices n JOIN cc_notice_devices d ON d.notice=n.id
                  WHERE (? IS NULL OR n.reseller=?) GROUP BY n.id ORDER BY n.created DESC,n.id DESC LIMIT 100""",(actor,actor))]
    def revoke(self,actor,nid):
        if not isinstance(nid,str) or not HEX.fullmatch(nid):raise NotFound()
        with self.store.tx() as c:
            n=c.execute("SELECT reseller FROM cc_notices WHERE id=?",(nid,)).fetchone()
            if n is None or (actor is not None and n["reseller"]!=actor):raise NotFound()
            c.execute("UPDATE cc_notices SET revoked=? WHERE id=? AND revoked IS NULL",(self.now,nid))
    def _eligible(self,con,c,device,customer,audience,row):
        if row["reseller"] is not None:
            route=self.support._route(c,con,device)
            if route.reseller!=row["reseller"] or route.customer!=customer:return False
        return con.execute("""SELECT 1 FROM devices d JOIN customers k ON k.id=d.customer_id
          WHERE d.id=? AND d.customer_id=? AND d.session_token_hash=? AND d.enabled=1 AND k.enabled=1""",(device,customer,audience)).fetchone() is not None
    def fetch(self,device,customer,aud):
        with self.db() as con,self.store.tx() as c:
            rows=c.execute("""SELECT n.id,n.title,n.body,n.mode,n.reseller,n.expires FROM cc_notices n
               JOIN cc_notice_devices d ON d.notice=n.id WHERE d.device=? AND d.customer=? AND d.audience=?
               AND d.acknowledged IS NULL AND n.revoked IS NULL AND n.expires>?
               ORDER BY CASE n.mode WHEN 'interrupt' THEN 0 ELSE 1 END,n.created,n.id LIMIT 30""",(device,customer,aud,self.now)).fetchall()
            result=[]
            for r in rows:
                if not self._eligible(con,c,device,customer,aud,r):continue
                result.append({k:r[k] for k in ("id","title","body","mode","expires")})
                c.execute("UPDATE cc_notice_devices SET offered=COALESCE(offered,?) WHERE notice=? AND device=?",(self.now,r["id"],device))
                if len(result)>=5:break
            return result
    def ack(self,device,customer,aud,nid):
        if not isinstance(nid,str) or not HEX.fullmatch(nid):raise NotFound()
        with self.db() as con,self.store.tx() as c:
            row=c.execute("""SELECT n.reseller,n.revoked,n.expires FROM cc_notices n JOIN cc_notice_devices d ON d.notice=n.id
               WHERE n.id=? AND d.device=? AND d.customer=? AND d.audience=? AND d.offered IS NOT NULL""",(nid,device,customer,aud)).fetchone()
            if row is None or not self._eligible(con,c,device,customer,aud,row):raise NotFound()
            c.execute("UPDATE cc_notice_devices SET acknowledged=COALESCE(acknowledged,?) WHERE notice=? AND device=?",(self.now,nid,device))


def install_messages(app,db,store,support,authenticate,signer):
    from app import web_auth
    from dashboard_v080 import _reseller_guard
    from epicare_service.signatures import audience, unb64
    msg=Messages(store,db,support)
    app.extensions["control_center_messages"]=msg
    def who(role):
        if role=="admin":return None,web_auth()
        row,denied=_reseller_guard(db)
        return (int(row["id"]) if row else None),denied
    def inbox(role):
        actor,denied=who(role)
        if denied:return denied
        if actor is not None:return redirect("/reseller/nachrichten/dialog")
        return render_template("cc/messages.html",threads=msg.threads(),role=role)
    def thread(role,rid=None):
        actor,denied=who(role)
        if denied:return denied
        rid=actor if role=="reseller" else rid
        try:
            if request.method=="POST":
                try:msg.send(rid,actor,request.form.get("body",""));flash("Nachricht gesendet.","success")
                except Refused as e:flash(str(e),"error")
                return redirect(request.path,code=303)
            partner,rows=msg.thread(rid,actor)
        except NotFound:abort(404)
        return render_template("cc/message_thread.html",role=role,partner=partner,rows=rows)
    def notices(role):
        actor,denied=who(role)
        if denied:return denied
        if request.method=="POST":
            try:
                if request.form.get("action")=="revoke":
                    msg.revoke(actor,request.form.get("id",""));flash("Mitteilung zurückgezogen.","success")
                else:
                    scope,_,value=request.form.get("target","").partition(":")
                    n=msg.notice(actor,scope,int(value or "0"),request.form.get("title",""),request.form.get("body",""),request.form.get("mode","normal"),int(request.form.get("hours","24")),request.form.get("confirm"))
                    flash(f"Mitteilung für {n} Geräte vorgemerkt.","success")
            except (Refused,ValueError) as e:flash(str(e) if isinstance(e,Refused) else "Eingabe ungültig.","error")
            except NotFound:abort(404)
            return redirect(request.path,code=303)
        customers,devices,resellers=msg.choices(actor)
        return render_template("cc/notices.html",role=role,customers=customers,devices=devices,resellers=resellers,rows=msg.history(actor),now=msg.now)
    def count(role):
        actor,denied=who(role)
        if denied:return jsonify(error="login"),401
        return jsonify(unread=msg.unread(actor))
    def preview(role):
        actor,denied=who(role)
        if denied:return jsonify(error="login"),401
        try:
            scope,_,value=request.args.get("target","").partition(":")
            return jsonify(msg.preview(actor,scope,int(value or "0")))
        except (Refused,ValueError,NotFound):return jsonify(error="invalid"),400
    for role in ("admin","reseller"):
        prefix="/"+role
        app.add_url_rule(prefix+"/nachrichten",f"cc_{role}_messages",lambda role=role:inbox(role))
        if role=="admin":
            app.add_url_rule(prefix+"/nachrichten/<int:rid>",f"cc_{role}_thread",lambda rid,role=role:thread(role,rid),methods=["GET","POST"])
        else:
            app.add_url_rule(prefix+"/nachrichten/dialog",f"cc_{role}_thread",lambda role=role:thread(role),methods=["GET","POST"])
        app.add_url_rule(prefix+"/nachrichten/ungelesen",f"cc_{role}_unread",lambda role=role:count(role))
        app.add_url_rule(prefix+"/mitteilungen",f"cc_{role}_notices",lambda role=role:notices(role),methods=["GET","POST"])
        app.add_url_rule(prefix+"/mitteilungen/vorschau",f"cc_{role}_notice_preview",lambda role=role:preview(role))

    # Use the already public/protected EpiCare route; preserve original API and
    # the exact cryptographic snapshot contract for every pre-2.1.1 client.
    original=app.view_functions.get("epicare_device")
    if original is None:raise RuntimeError("EpiCare device endpoint missing")
    def device():
        if request.content_length is None or request.content_length>16384:return original()
        body=request.get_json(silent=True)
        if not isinstance(body,dict):return original()
        action=body.get("action")
        if action=="report_context":
            from .report_context import submit
            auth=request.headers.get("Authorization","")
            with db() as con:row=authenticate(con,auth)
            if row is None or str(row[2]).lower() not in ANDROID:return jsonify(error="device_not_authorized"),401
            try:
                if set(body)!={"action","payload"}:raise Refused("invalid")
                result=submit(store,int(row[0]),int(row[1]),audience(auth[7:].strip()),body["payload"])
                return jsonify(result)
            except (ValueError,TypeError,NotFound):return jsonify(error="invalid_or_unavailable"),400
        if action=="notice_ack":
            auth=request.headers.get("Authorization","")
            with db() as con:row=authenticate(con,auth)
            if row is None or str(row[2]).lower() not in ANDROID:return jsonify(error="device_not_authorized"),401
            payload=body.get("payload")
            if set(body)!={"action","payload"} or not isinstance(payload,dict) or set(payload)!={"id"}:
                return jsonify(error="invalid"),400
            try:msg.ack(int(row[0]),int(row[1]),audience(auth[7:].strip()),payload["id"])
            except (Refused,NotFound,ValueError,TypeError):return jsonify(error="invalid_or_unavailable"),400
            return jsonify(ok=True)
        response=app.make_response(original())
        payload=body.get("payload")
        if action not in {"hello","poll"} or response.status_code!=200 or not isinstance(payload,dict):
            return response
        try:
            auth=request.headers.get("Authorization","")
            with db() as con:row=authenticate(con,auth)
            if row is None or str(row[2]).lower() not in ANDROID:return response
            aud=audience(auth[7:].strip())
            with store.tx() as c:
                state=c.execute("SELECT build,customer FROM device_state WHERE device=?",(int(row[0]),)).fetchone()
            if state is None or state["build"]<MIN_BUILD or int(state["customer"])!=int(row[1]):return response
            data=response.get_json()
            signed=json.loads(unb64(data["envelope"]["body"]))
            if signed["aud"]!=aud or signed["kind"]!="snapshot":return response
            snap=signed["payload"]
            snap["support_context"]=1
            snap["notices"]=msg.fetch(int(row[0]),int(row[1]),aud)
            data["envelope"]=signer.sign("snapshot",aud,store.clock(),snap)
            return jsonify(data)
        except Exception:
            # Notification failure must never disable playback or EpiCare.
            app.logger.exception("control center notice delivery deferred")
            return response
    app.view_functions["epicare_device"]=device
