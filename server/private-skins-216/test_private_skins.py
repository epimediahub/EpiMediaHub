import hashlib, sqlite3, tempfile, unittest
from pathlib import Path
from flask import Flask, session, render_template_string
from private_skins import install_private_skins

class TestPrivateSkins(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.dbfile=self.path/'fixture.db'
        self.pack=self.path/'pack.zip';self.pack.write_bytes(b'fixture-private-payload')
        def db():
            con=sqlite3.connect(self.dbfile);con.row_factory=sqlite3.Row;return con
        self.db=db
        with db() as con:
            con.executescript('CREATE TABLE customers(id INTEGER PRIMARY KEY,enabled INTEGER);CREATE TABLE devices(id INTEGER PRIMARY KEY,customer_id INTEGER,session_token_hash TEXT,enabled INTEGER); INSERT INTO customers VALUES(1,1),(2,1);')
            for n in (1,2):con.execute('INSERT INTO devices VALUES(?,?,?,1)',(n,1,hashlib.sha256(str(n).encode()).hexdigest()))
        app=Flask(__name__);app.secret_key='fixture'
        @app.get('/admin/fixture')
        def csrf():return render_template_string('{{private_skin_csrf}}')
        install_private_skins(app,db,lambda:None if session.get('admin') else ('Forbidden',403),self.pack)
        self.client=app.test_client()
    def tearDown(self):self.temp.cleanup()
    def auth(self,n):return {'Authorization':'Bearer '+str(n)}
    def set_admin(self):
        with self.client.session_transaction() as s:s['admin']=True
        return self.client.get('/admin/fixture').text
    def grant(self,n,value='1'):
        return self.client.post(f'/admin/devices/{n}/private-skins',data={'csrf':self.set_admin(),'grant':value})
    def test_denies_unauthenticated_or_ungranted(self):
        self.assertEqual(self.client.get('/v1/device/private-skins').status_code,401)
        self.assertFalse(self.client.get('/v1/device/private-skins',headers=self.auth(1)).json['allowed'])
        self.assertEqual(self.client.get('/v1/device/private-skins/pack',headers=self.auth(1)).status_code,403)
    def test_grant_scope_revoke_and_no_cache(self):
        self.assertEqual(self.grant(1).status_code,303)
        response=self.client.get('/v1/device/private-skins',headers=self.auth(1))
        self.assertTrue(response.json['allowed'])
        self.assertEqual(response.json['sha256'],hashlib.sha256(self.pack.read_bytes()).hexdigest())
        self.assertFalse(self.client.get('/v1/device/private-skins',headers=self.auth(2)).json['allowed'])
        response=self.client.get('/v1/device/private-skins/pack',headers=self.auth(1))
        self.assertEqual(response.data,self.pack.read_bytes());self.assertIn('no-store',response.headers['Cache-Control']);response.close()
        self.grant(1,'0')
        self.assertEqual(self.client.get('/v1/device/private-skins/pack',headers=self.auth(1)).status_code,403)
    def test_nonadmin_and_csrf_mutation_denied(self):
        self.assertEqual(self.client.post('/admin/devices/1/private-skins',data={'grant':'1'}).status_code,403)
        self.set_admin()
        self.assertEqual(self.client.post('/admin/devices/1/private-skins',data={'grant':'1','csrf':'bad'}).status_code,403)
    def test_moved_disabled_and_repaired_devices_lose_grant(self):
        self.grant(1)
        with self.db() as con:con.execute('UPDATE devices SET customer_id=2 WHERE id=1')
        self.assertFalse(self.client.get('/v1/device/private-skins',headers=self.auth(1)).json['allowed'])
        with self.db() as con:con.execute('UPDATE devices SET customer_id=1,enabled=0 WHERE id=1')
        self.assertEqual(self.client.get('/v1/device/private-skins',headers=self.auth(1)).status_code,401)
if __name__=='__main__':unittest.main()
