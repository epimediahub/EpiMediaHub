import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import hashlib

from update_control import authenticate, campaign, effective, migrate, report, stop_all, install

TOKEN = "test-token-only-" + "x"*32
SCHEMA = """
CREATE TABLE customers(id INTEGER PRIMARY KEY,name TEXT,enabled INTEGER);
CREATE TABLE devices(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),device_id TEXT,
    platform TEXT,session_token_hash TEXT,enabled INTEGER);
INSERT INTO customers VALUES(1,'Customer One',1),(2,'Customer Two',1),(3,'Disabled',0);
"""
def setup(con):
    con.executescript(SCHEMA)
    for i,c,platform,enabled in [(1,1,"android",1),(2,1,"firetv",1),(3,2,"android",1),(4,3,"android",1),(5,1,"android",0),(6,1,"enigma2",1)]:
        token = TOKEN+str(i)
        con.execute("INSERT INTO devices VALUES(?,?,?,?,?,?)",(i,c,"dev"+str(i),platform,hashlib.sha256(token.encode()).hexdigest(),enabled))
    migrate(con)

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(":memory:")
        setup(self.con)
        self.now=1000
    def tearDown(self):
        self.con.close()
    def set(self,scope,ids,mode="optional",build=2010,hours=24,confirmed=False):
        return campaign(self.con,scope,ids,mode,build,hours,self.now,confirmed)
    def grant(self,device=1,customer=1,installed=2008,now=None):
        return effective(self.con,device,customer,installed,self.now if now is None else now)
    def test_default_and_target_version(self):
        self.assertEqual(self.grant(),{"mode":"off"})
        self.set("global",[])
        self.assertEqual(self.grant()["target_build"],2010)
        self.assertEqual(self.grant(installed=2010),{"mode":"off"})
        self.assertEqual(self.grant(installed=2011),{"mode":"off"})
    def test_explicit_mandatory_and_lease(self):
        with self.assertRaises(ValueError): self.set("global",[],"required")
        self.set("global",[],"required",hours=1,confirmed=True)
        self.assertEqual(self.grant()["lease_seconds"],45)
        self.assertEqual(self.grant(now=4599)["lease_seconds"],1)
        self.assertEqual(self.grant(now=4600),{"mode":"off"})
    def test_customer_device_precedence(self):
        self.set("global",[],"required",confirmed=True)
        self.set("customer",[1],"optional")
        self.set("device",[2],"off")
        self.assertEqual(self.grant()["mode"],"optional")
        self.assertEqual(self.grant(device=2),{"mode":"off"})
        self.assertEqual(self.grant(device=3,customer=2)["mode"],"required")
    def test_multi_and_stop(self):
        self.set("device",[1,3],"required",confirmed=True)
        self.assertEqual(self.grant()["mode"],"required")
        self.assertEqual(self.grant(device=2),{"mode":"off"})
        self.assertEqual(self.grant(device=3,customer=2)["mode"],"required")
        stop_all(self.con,self.now)
        self.assertEqual(self.grant(),{"mode":"off"})
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM update_audit").fetchone()[0],3)
    def test_bad_input_no_partial_writes(self):
        for args in [("device",[1,999]),("device",[5]),("customer",[3]),("global",[1]),("wrong",[])]:
            with self.assertRaises(ValueError): self.set(*args)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0],0)
        with self.assertRaises(ValueError): self.set("global",[],hours=100)
        with self.assertRaises(ValueError): self.set("global",[],build=True)
    def test_token_scopes_and_revoked(self):
        self.assertIsNone(authenticate(self.con,"Bearer bogus"))
        self.assertEqual(authenticate(self.con,"Bearer "+TOKEN+"1")[:2],(1,1))
        self.assertIsNone(authenticate(self.con,"Bearer "+TOKEN+"4"))
        self.assertIsNone(authenticate(self.con,"Bearer "+TOKEN+"5"))
    def test_reports(self):
        report(self.con,1,2008,"2.0.3","checked","",1000)
        report(self.con,1,2010,"2.0.5","checked","",1001)
        self.assertEqual(self.con.execute("SELECT build,version FROM update_reports").fetchall(),[(2010,"2.0.5")])

class StagingTests(unittest.TestCase):
    def test_additive_overlay_and_unknown_anchor(self):
        from prepare_server_patch import prepare
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"source"; src.mkdir()
            (src/"templates").mkdir()
            wsgi=src/"wsgi.py"
            original="from app import app, db, digest\ninstall_dashboard_v080(app, db)\n"
            wsgi.write_text(original)
            template=src/"templates/dashboard_v080.html"
            html='<div class="hierarchy-topbar-actions">Existing links</div>'
            template.write_text(html)
            dest=Path(tmp)/"stage"
            prepare(src,dest)
            self.assertEqual(wsgi.read_text(),original)
            self.assertEqual(template.read_text(),html)
            self.assertIn("install_update_control(app, db)",(dest/"wsgi.py").read_text())
            self.assertIn("/admin/app-updates",(dest/"templates/dashboard_v080.html").read_text())
            self.assertTrue((dest/"update_control.py").is_file())
            template.write_text("<div>unknown template</div>")
            with self.assertRaises(ValueError): prepare(src,Path(tmp)/"bad")
            self.assertFalse((Path(tmp)/"bad").exists())

try:
    from flask import Flask
except ImportError:
    Flask = None

@unittest.skipIf(Flask is None,"Flask unavailable locally; required in CI")
class RouteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        path=Path(self.temp.name)/"test.db"
        self.db=lambda:sqlite3.connect(path)
        with self.db() as con: setup(con)
        self.app=Flask(__name__,template_folder=str(Path(__file__).parent.resolve()))
        self.app.secret_key="only-test-secret"
        install(self.app,self.db)
        self.client=self.app.test_client()
    def tearDown(self): self.temp.cleanup()
    def post(self,i,**kw):
        return self.client.post("/v1/device/app-update",headers={"Authorization":"Bearer "+TOKEN+str(i)},json=dict(build=2008,version="2.0.3",**kw))
    def login(self):
        with self.client.session_transaction() as s:s["admin"]=True
        self.assertEqual(self.client.get("/admin/app-updates").status_code,200)
        with self.client.session_transaction() as s:return s["_epi_update_csrf"]
    def test_auth_csrf_and_scope(self):
        self.assertEqual(self.client.get("/admin/app-updates").status_code,403)
        self.assertEqual(self.client.post("/admin/app-updates",data={}).status_code,403)
        csrf=self.login()
        self.assertEqual(self.client.post("/admin/app-updates",data={"action":"stop_all"}).status_code,403)
        response=self.client.post("/admin/app-updates",data={"_epi_update_csrf":csrf,"action":"set","scope":"device",
            "device_ids":["1"],"mode":"required","target_build":"2010","hours":"24","confirm":"PFLICHTUPDATE"})
        self.assertEqual(response.status_code,303)
        self.assertEqual(self.post(1).json["mode"],"required")
        self.assertEqual(self.post(2,device_id=1).json,{"mode":"off"})
        self.assertEqual(self.post(4).status_code,401)
        self.assertEqual(self.post(5).status_code,401)
        self.assertEqual(self.post(6).json,{"mode":"off"})
        self.assertEqual(self.post(1).headers["Cache-Control"],"no-store, private")
        self.assertEqual(self.client.post("/admin/app-updates",data={"_epi_update_csrf":csrf,"action":"stop_all"}).status_code,303)
        self.assertEqual(self.post(1).json,{"mode":"off"})
    def test_malformed(self):
        self.assertEqual(self.client.post("/v1/device/app-update",json={}).status_code,400)
        self.assertEqual(self.post(1,status=[]).status_code,400)

if __name__=="__main__":unittest.main()
