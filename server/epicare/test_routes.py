"""Integration with provisioning-style Flask session/bearer authentication."""
import contextlib
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from flask import Flask
from cryptography.hazmat.primitives.asymmetric import rsa
from store import Store
from signatures import EnvelopeSigner,audience,unb64
from routes import install,CSRF

class EpiCareRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signer=EnvelopeSigner(rsa.generate_private_key(public_exponent=65537,key_size=3072))
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=os.path.join(self.temp.name,"provisioning.sqlite")
        self.store=Store(os.path.join(self.temp.name,"epicare.sqlite"))
        with sqlite3.connect(self.path) as con:
            con.executescript("CREATE TABLE customers(id INTEGER PRIMARY KEY,enabled INTEGER);CREATE TABLE devices(id INTEGER PRIMARY KEY,customer_id INTEGER,platform TEXT,session_token_hash TEXT,enabled INTEGER);")
            con.executemany("INSERT INTO customers VALUES(?,1)",[(10,),(20,)])
            con.executemany("INSERT INTO devices VALUES(?,?,?,?,1)",[(1,10,"firetv",audience("paired-token-1234567890")),(2,20,"androidtv",audience("paired-token-0987654321"))])
        @contextlib.contextmanager
        def db():
            with sqlite3.connect(self.path) as con: yield con
        def authenticate(con,authorization):
            if not authorization.startswith("Bearer "): return None
            return con.execute("SELECT d.id,d.customer_id,d.platform FROM devices d JOIN customers c ON c.id=d.customer_id WHERE d.session_token_hash=? AND d.enabled=1 AND c.enabled=1",(audience(authorization[7:].strip()),)).fetchone()
        app=Flask(__name__,template_folder=str(Path(__file__).parent))
        app.secret_key="fixture-only-not-production"
        app.testing=True
        install(app,db,self.store,self.signer,authenticate)
        self.client=app.test_client()
        self.a="paired-token-1234567890"
        self.b="paired-token-0987654321"
    def tearDown(self):
        self.temp.cleanup()
    def send(self,token,action,payload):
        return self.client.post("/v1/device/epicare",json={"action":action,"payload":payload},headers={"Authorization":"Bearer "+token})
    def hello(self,token):
        return self.send(token,"hello",{"build":2100,"version":"2.1.0","platform":"fire_tv"})
    def login(self):
        with self.client.session_transaction() as s: s["admin"]=True
        self.assertEqual(self.client.get("/admin/epicare").status_code,200)
        with self.client.session_transaction() as s: return s[CSRF]
    def test_device_auth_and_admin_routes_are_separate(self):
        self.assertEqual(self.hello("invalid").status_code,401)
        self.assertEqual(self.client.get("/admin/epicare").status_code,403)
        self.assertEqual(self.client.post("/admin/epicare",data={"action":"flag"}).status_code,403)
        self.assertEqual(self.hello(self.a).status_code,200)
        self.assertEqual(self.client.get("/admin/epicare",headers={"Authorization":"Bearer "+self.a}).status_code,403)
        with self.client.session_transaction() as s:s["admin"]=True
        self.assertEqual(self.client.post("/v1/device/epicare",json={"action":"hello","payload":{}}).status_code,401)
        self.assertEqual(self.client.post("/admin/epicare",data={"action":"flag"}).status_code,403)
    def test_signed_commands_and_scope(self):
        self.hello(self.a);self.hello(self.b)
        self.store.set_flag("remote",True)
        self.assertEqual(self.send(self.a,"remote_permission",{"enabled":True}).status_code,200)
        cid=self.store.enqueue(1,"diagnose",{})
        a=self.send(self.a,"poll",{}).get_json()
        b=self.send(self.b,"poll",{}).get_json()
        self.assertEqual(json.loads(unb64(a["commands"]["body"]))["payload"][0]["id"],cid)
        self.assertEqual(json.loads(unb64(b["commands"]["body"]))["payload"],[])
        self.assertEqual(self.send(self.b,"claim",{"id":cid}).status_code,400)
        claim=self.send(self.a,"claim",{"id":cid})
        self.assertEqual(claim.status_code,200)
        envelope=json.loads(unb64(claim.get_json()["envelope"]["body"]))
        self.assertEqual(envelope["aud"],audience(self.a))
        self.assertEqual(envelope["kind"],"claim")
        self.assertEqual(self.send(self.a,"claim",{"id":cid}).status_code,400)
        self.assertEqual(self.send(self.a,"complete",{"id":cid,"result":"success"}).status_code,200)
    def test_remote_consent_and_config_ack(self):
        self.hello(self.a);self.hello(self.b)
        self.store.set_flag("remote",True)
        rev=self.store.set_config("device",1,{"senior":True})
        self.assertEqual(self.send(self.a,"remote_permission",{"enabled":"yes"}).status_code,400)
        self.assertEqual(self.send(self.a,"remote_permission",{"enabled":True}).status_code,200)
        self.assertEqual(self.send(self.a,"config_ack",{"revision":rev,"applied":["senior"]}).status_code,200)
        self.assertEqual(self.send(self.b,"config_ack",{"revision":rev,"applied":["senior"]}).status_code,400)
        self.assertEqual(self.send(self.a,"remote_permission",{"enabled":False}).status_code,200)
        self.assertEqual(self.send(self.a,"config_ack",{"revision":rev,"applied":["senior"]}).status_code,400)
    def test_report_and_telemetry_consent(self):
        self.hello(self.a)
        self.store.set_flag("support",True)
        self.store.set_flag("monitor",True)
        report={"id":"a"*32,"issue":"no_picture","confirmed":True,"diagnostic":{"error":"decoder"}}
        self.assertEqual(self.send(self.a,"report",dict(report,diagnostic={"url":"secret"})).status_code,400)
        self.assertEqual(self.send(self.a,"report",report).status_code,200)
        self.assertEqual(len(self.send(self.a,"reports",{}).get_json()["reports"]),1)
        event={"id":"b"*32,"event":"playback_error","error":"decoder"}
        self.assertEqual(self.send(self.a,"event",event).status_code,400)
        self.assertEqual(self.send(self.a,"consent",{"enabled":True}).status_code,200)
        self.assertEqual(self.send(self.a,"event",event).status_code,200)
        self.assertEqual(self.send(self.a,"consent",{"enabled":False}).status_code,200)
        self.assertEqual(self.store.summary()["events"],[])
    def test_helper_single_use_and_revoked_pairing(self):
        self.hello(self.a)
        self.store.set_flag("support",True);self.store.set_flag("trusted_helper",True)
        code=self.send(self.a,"helper_code",{"confirmed":True}).get_json()["code"]
        self.assertEqual(self.client.get("/epicare/help").status_code,200)
        with self.client.session_transaction() as sess:csrf=sess["_epicare_help_csrf"]
        data={"_epicare_help_csrf":csrf,"code":code,"issue":"device_swap","confirm":"yes"}
        self.assertEqual(self.client.post("/epicare/help",data=data).status_code,200)
        with self.client.session_transaction() as sess:data["_epicare_help_csrf"]=sess["_epicare_help_csrf"]
        self.assertEqual(self.client.post("/epicare/help",data=data).status_code,400)
        self.assertEqual(self.send(self.a,"reports",{}).get_json()["reports"][0]["issue"],"device_swap")
        code=self.send(self.a,"helper_code",{"confirmed":True}).get_json()["code"]
        with sqlite3.connect(self.path) as con:con.execute("UPDATE devices SET enabled=0 WHERE id=1")
        with self.client.session_transaction() as sess:data["_epicare_help_csrf"]=sess["_epicare_help_csrf"]
        data["code"]=code
        self.assertEqual(self.client.post("/epicare/help",data=data).status_code,400)
    def test_alerts_are_admin_only_and_ack_requires_csrf(self):
        self.hello(self.a);self.store.set_flag("support",True)
        self.send(self.a,"report",{"id":"a"*32,"issue":"no_audio","confirmed":True,"diagnostic":{}})
        self.assertEqual(self.client.get("/admin/epicare/alerts").status_code,403)
        csrf=self.login()
        alerts=self.client.get("/admin/epicare/alerts").get_json()
        self.assertEqual(alerts["unread"],1)
        data={"action":"ack_alert","alert_id":alerts["recent"][0]["id"]}
        self.assertEqual(self.client.post("/admin/epicare",data=data).status_code,403)
        self.assertEqual(self.client.post("/admin/epicare",data=dict(data,_epicare_csrf=csrf)).status_code,303)
        self.assertEqual(self.client.get("/admin/epicare/alerts").get_json()["unread"],0)
    def test_admin_confirmation_and_revoked_token(self):
        self.hello(self.a)
        csrf=self.login()
        body={"_epicare_csrf":csrf,"action":"flag","flag":"remote","enabled":"on"}
        self.assertEqual(self.client.post("/admin/epicare",data=body).status_code,303)
        self.assertFalse(self.store.snapshot(1,10)["flags"]["remote"])
        self.assertEqual(self.client.post("/admin/epicare",data=dict(body,confirm="BESTÄTIGEN")).status_code,303)
        self.assertTrue(self.store.snapshot(1,10)["flags"]["remote"])
        with sqlite3.connect(self.path) as con: con.execute("UPDATE devices SET enabled=0 WHERE id=1")
        self.assertEqual(self.send(self.a,"poll",{}).status_code,401)
        self.assertEqual(self.client.post("/admin/epicare",data={"_epicare_csrf":csrf,"action":"command","device":"1","command":"diagnose","confirm":"BESTÄTIGEN"}).status_code,303)
        self.assertEqual(self.store.pending(1,10),[])
if __name__=="__main__": unittest.main()
