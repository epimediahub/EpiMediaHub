"""Exact hostname migrations, transaction/rollback, auth, no credential exposure."""
import json,re
import unittest
from test_support import Base, APP, db, I
from control_center.domain_switch import hostname,replace_host,Refused

class Domain(Base):
    def setUp(self):
        super().setUp()
        self.dom=APP.extensions["control_center_domains"]
        self.old="alt.example.com";self.new="neu.example.com"
        self.cfg={"playlist_url":"https://User:Pass@ALT.example.com:8443/path/alt.example.com?q=alt.example.com&password=SECRET#foo","epg_url":"http://alt.example.com/guide","private":"alt.example.com"}
        self.xt={"xtream_server":"https://alt.example.com:443","xtream_username":"SYNTHETIC_USER","xtream_password":"SYNTHETIC_SECRET"}
        self.other={"playlist_url":"https://alt.example.com.other.com/path?host=alt.example.com"}
        with db() as c:
            for k,v in (("A1",self.cfg),("B1",self.xt),("D1",self.other)):
                c.execute("UPDATE customer_playlists SET config_json=? WHERE customer_id=?",(json.dumps(v),self.ids["c"+k]))
            c.execute("UPDATE customers SET config_json=? WHERE id=?",(json.dumps(self.xt),self.ids["cA1"]))
            c.execute("UPDATE customer_playlists SET enabled=0 WHERE customer_id=?",(self.ids["cB1"],))
    def config(self,k):
        with db() as c:return json.loads(c.execute("SELECT config_json FROM customer_playlists WHERE customer_id=?",(self.ids["c"+k],)).fetchone()[0])
    def versions(self):
        with db() as c:return {r["id"]:r["config_version"] for r in c.execute("SELECT id,config_version FROM devices")}
    def preview(self):return self.dom.preview(self.old,self.new)[2]
    def apply(self):return self.dom.apply(self.old,self.new,self.preview()["digest"])
    def test_exact_host_and_rollback(self):
        before=self.versions();p=self.preview()
        self.assertEqual((p["customers"],p["devices"],p["playlists"],p["records"]),(2,2,2,3))
        self.assertEqual(self.config("A1"),self.cfg)
        self.apply()
        self.assertEqual(self.config("A1")["playlist_url"],self.cfg["playlist_url"].replace("ALT.example.com:","neu.example.com:",1))
        self.assertEqual(self.config("A1")["private"],self.old)
        self.assertEqual(self.config("A1")["epg_url"],"http://neu.example.com/guide")
        self.assertEqual(self.config("B1"),dict(self.xt,xtream_server="https://neu.example.com:443"))
        self.assertEqual(self.config("D1"),self.other)
        after=self.versions()
        for d in before:self.assertEqual(after[d],before[d]+int(d in [self.ids["dA1"],self.ids["dB1"]]))
        self.assertEqual(self.preview()["records"],0)
        record=self.dom.history()[0]
        with db() as c:
            audit=str([dict(r) for r in c.execute("SELECT * FROM cc_domain_rows")])
        self.assertNotIn("SECRET",audit);self.assertNotIn("User:Pass",audit)
        self.dom.rollback(record["id"])
        self.assertEqual(self.config("A1"),self.cfg);self.assertEqual(self.config("B1"),self.xt)
        self.assertEqual(self.preview()["records"],3)
    def test_stale_preview_and_atomic_undo(self):
        p=self.preview()
        with db() as c:c.execute("UPDATE customer_playlists SET config_json=? WHERE customer_id=?",(json.dumps(dict(self.xt,extra="new")),self.ids["cB1"]))
        with self.assertRaises(Refused):self.dom.apply(self.old,self.new,p["digest"])
        self.assertEqual(self.config("A1"),self.cfg)
        self.apply();rid=self.dom.history()[0]["id"]
        with db() as c:c.execute("UPDATE customer_playlists SET config_json=? WHERE customer_id=?",(json.dumps(dict(self.xt,extra="later")),self.ids["cB1"]))
        with self.assertRaises(Refused):self.dom.rollback(rid)
        self.assertIn("neu.example.com",self.config("A1")["playlist_url"])
    def test_actual_device_sync(self):
        def config(key,version):
            r=self.device.get("/v1/device/config?version="+str(version),headers={"Authorization":"Bearer "+I.TOKENS[key]})
            self.assertEqual(r.status_code,200)
            return r.get_json()
        original=config("A1",0)
        self.apply()
        changed=config("A1",original["config_version"])
        self.assertTrue(changed["changed"])
        self.assertEqual(changed["config_version"],original["config_version"]+1)
        old,new=original["config"]["playlists"][0],changed["config"]["playlists"][0]
        self.assertEqual(old["id"],new["id"])
        self.assertEqual(new["playlist_url"],self.cfg["playlist_url"].replace("ALT.example.com:","neu.example.com:",1))
        self.assertEqual(new["epg_url"],"http://neu.example.com/guide")
        self.assertFalse(config("D1",self.versions()[self.ids["dD1"]])["changed"])
        reply=self.device.post("/v1/device/sync-result",json={"config_version":changed["config_version"],"status":"ok"},headers={"Authorization":"Bearer "+I.TOKENS["A1"]})
        self.assertEqual(reply.status_code,200)
        self.assertEqual(config("A1",changed["config_version"])["applied_config_version"],changed["config_version"])
        self.assertEqual(self.device.get("/v1/device/config").status_code,401)
    def test_domain_validation(self):
        for v in ("127.0.0.1","localhost","http://alt.example.com:80","https://name:pw@alt.example.com","alt.example.com/path","*.example.com","foo..com","foo.com?x=1"):
            with self.subTest(v=v),self.assertRaises(Refused):hostname(v)
        self.assertEqual(hostname("HTTPS://ALT.EXAMPLE.COM/"),self.old)
        self.assertEqual(replace_host("https://other.example.com/alt.example.com",self.old,self.new)[1],None)
    def test_dashboard_guard_confirmation_and_no_passwords(self):
        path="/admin/domainwechsel"
        self.assertNotEqual(self.a.get(path).status_code,200)
        self.assertNotEqual(APP.test_client().get(path).status_code,200)
        self.assertEqual(self.admin.get(path).status_code,200)
        self.assertEqual(self.admin.post(path,data=dict(action="preview",old=self.old,new=self.new)).status_code,403)
        response=I.post(self.admin,path,action="preview",old=self.old,new=self.new)
        self.assertEqual(response.status_code,200)
        self.assertNotIn(b"SECRET",response.data);self.assertNotIn(b"User:Pass",response.data)
        self.assertIn(b"Vorschau",response.data)
        digest=re.search(rb'name="digest" value="([a-f0-9]+)"',response.data).group(1).decode()
        I.post(self.admin,path,action="apply",digest=digest)
        self.assertEqual(self.config("A1"),self.cfg)
        I.post(self.admin,path,action="preview",old=self.old,new=self.new)
        self.assertEqual(I.post(self.admin,path,action="apply",digest=digest,confirm="yes").status_code,303)
        self.assertEqual(self.config("B1")["xtream_server"],"https://neu.example.com:443")
