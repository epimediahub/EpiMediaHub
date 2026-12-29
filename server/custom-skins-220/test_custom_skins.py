import copy, hashlib, json, os, sqlite3, subprocess, sys, tempfile, threading, unittest, uuid
from pathlib import Path
from flask import Flask
import custom_skins as M

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE / 'custom-skin-v1.json').read_text())
# Tabellen wie in server/epimediahub_provisioning/app.py
TABLES = '''CREATE TABLE customers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,config_json TEXT NOT NULL DEFAULT '{}',enabled INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
CREATE TABLE devices(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,device_id TEXT NOT NULL,platform TEXT NOT NULL,
  session_token_hash TEXT NOT NULL UNIQUE,enabled INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,UNIQUE(customer_id,device_id));
CREATE TABLE private_skin_grants(device INTEGER PRIMARY KEY, customer INTEGER NOT NULL, session_hash TEXT NOT NULL, granted INTEGER NOT NULL);
INSERT INTO customers(id,name,created_at) VALUES(1,'A','x'),(2,'B','x');'''
digest = lambda token: hashlib.sha256(token.encode()).hexdigest()


class Base(unittest.TestCase):
    enabled = True

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.file = Path(self.temp.name) / 'p.db'; self.now = [1_800_000_000]
        with self.db() as con:
            con.executescript(TABLES)
            for n, customer in ((1, 1), (2, 1), (3, 2)):
                con.execute('INSERT INTO devices(id,customer_id,device_id,platform,session_token_hash,created_at) VALUES(?,?,?,?,?,?)', (n, customer, f'tv{n}', 'android', digest(f't{n}'), 'x'))
        self.app = Flask(__name__); M.install_custom_skins(self.app, self.db, self.enabled, lambda: self.now[0]); self.client = self.app.test_client()

    def tearDown(self): self.temp.cleanup()

    def db(self):
        con = sqlite3.connect(self.file, timeout=10); con.row_factory = sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con

    def sql(self, text, *a):
        with self.db() as con: return con.execute(text, a).fetchall()

    def design(self, **changes):
        d = copy.deepcopy(CONTRACT['gueltig']); d.pop('skin_id'); d.pop('revision'); d.update(changes); return d

    def call(self, method, path='', device=1, body=None, key=None, token=None, **headers):
        h = {'Authorization': 'Bearer ' + (token or f't{device}'), **headers}
        if method == 'POST': h['Idempotency-Key'] = key or str(uuid.uuid4())
        return self.client.open('/v1/device/custom-skins' + path, method=method, headers=h, json=body)

    def make(self, device=1, **changes):
        r = self.call('POST', device=device, body=self.design(**changes)); self.assertEqual(r.status_code, 201, r.text); return r.json['skin_id']

    def ids(self, device=1): return [s['skin_id'] for s in self.call('GET', device=device).json['skins']]


class Vertrag(Base):
    def test_gemeinsame_beispiele(self):
        for case in CONTRACT['faelle']:
            with self.subTest(case['name']):
                d = self.design(**case.get('aendern', {})); [d.pop(k) for k in case.get('entfernen', [])]; self.now[0] += 3600
                r = self.call('POST', body=d); self.assertEqual(r.status_code, 201 if case['ok'] else 400, r.text)
                if case['ok']:
                    skin = next(s for s in r.json['skins'] if s['skin_id'] == r.json['skin_id']); self.assertEqual({k: skin[k] for k in d}, d)
                    self.call('DELETE', '/' + skin['skin_id'])

    def test_bereinigter_text_ist_gueltig(self):
        for raw in ('  Mein\u00a0 Design\u202e ', 'A\u0308b', 'x\ty'): self.assertEqual(M.clean_text(M.clean_text(raw)), M.clean_text(raw))
        self.assertEqual(M.clean_text('  Mein\u00a0 Design\u202e '), 'Mein Design')

    def test_kaputte_anfragen(self):
        url, h = '/v1/device/custom-skins', {'Authorization': 'Bearer t1', 'Idempotency-Key': str(uuid.uuid4())}
        good = json.dumps(self.design())
        for data, kind in ((b'{', 'application/json'), (b'[]', 'application/json'), (b'null', 'application/json'), (b'\xff\xfe', 'application/json'), (good.encode(), 'text/plain'), (b'[' * 1500, 'application/json'),
                           (good[:-1].encode() + b',"label":"Zweiter"}', 'application/json'), (good.encode() + b' ' * 3000, 'application/json')):
            self.assertEqual(self.client.post(url, data=data, content_type=kind, headers=h).status_code, 400, data[:40])
        self.assertEqual(self.call('POST', body=self.design(), key='x').status_code, 400); self.assertEqual(self.ids(), [])


class Besitz(Base):
    def test_ohne_gueltige_sitzung(self):
        skin = self.make()
        for token in ('falsch', digest('t1'), ' '):
            for method, path in (('GET', ''), ('POST', ''), ('PUT', '/' + skin), ('DELETE', '/' + skin)): self.assertEqual(self.call(method, path, token=token, body=self.design()).status_code, 401)
        self.assertEqual(self.client.get('/v1/device/custom-skins').status_code, 401); self.assertEqual(self.ids(), [skin])

    def test_geraete_und_kunden_sind_getrennt(self):
        skin = self.make(1)
        for other in (2, 3):                                 # zweites Geraet desselben Kunden und fremder Kunde
            self.assertEqual(self.ids(other), []); self.assertEqual(self.call('PUT', '/' + skin, other, dict(self.design(), revision=1)).status_code, 404)
            self.assertEqual(self.call('DELETE', '/' + skin, other).json['skins'], [])
        self.assertEqual(self.ids(1), [skin])

    def test_fremd_und_unbekannt_sehen_gleich_aus(self):
        skin, body = self.make(1), dict(self.design(), revision=1); a, b = self.call('PUT', '/' + skin, 3, body), self.call('PUT', '/custom_' + str(uuid.uuid4()), 3, body); self.assertEqual((a.status_code, a.json), (b.status_code, b.json))

    def test_kennung_im_rumpf_wird_nie_uebernommen(self):
        for extra in (dict(skin_id=CONTRACT['gueltig']['skin_id']), dict(device=3), dict(customer=2), dict(family=True)): self.assertEqual(self.call('POST', body=self.design(**extra)).status_code, 400)

    def test_neue_sitzung_desselben_geraets_behaelt_die_designs(self):
        skin = self.make(1); self.sql('UPDATE devices SET session_token_hash=? WHERE id=1', digest('neu')); self.assertEqual(self.call('GET', device=1).status_code, 401)
        self.assertEqual([s['skin_id'] for s in self.call('GET', token='neu').json['skins']], [skin])

    def test_kundenwechsel_eines_geraets(self):
        skin = self.make(1); self.sql('UPDATE devices SET customer_id=2 WHERE id=1'); self.assertEqual(self.ids(1), []); self.assertEqual(self.call('PUT', '/' + skin, 1, dict(self.design(), revision=1)).status_code, 404)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM custom_skins')[0][0], 0)

    def test_sperren_und_loeschen(self):
        self.make(1); self.sql('UPDATE devices SET enabled=0 WHERE id=1'); self.assertEqual(self.call('GET').status_code, 401); self.sql('UPDATE devices SET enabled=1 WHERE id=1'); self.assertEqual(len(self.ids()), 1)
        self.sql('UPDATE customers SET enabled=0 WHERE id=1'); self.assertEqual(self.call('GET').status_code, 401); self.sql('UPDATE customers SET enabled=1 WHERE id=1')
        self.sql('DELETE FROM devices WHERE id=1'); self.assertEqual(self.sql('SELECT COUNT(*) FROM custom_skins')[0][0], 0); self.assertEqual(self.sql('SELECT COUNT(*) FROM custom_skin_writes')[0][0], 0)


class Ablauf(Base):
    def test_anlegen_aendern_loeschen(self):
        skin = self.make(); self.assertRegex(skin, M.SKIN_ID); r = self.call('PUT', '/' + skin, body=dict(self.design(label='Neu'), revision=1)); self.assertEqual((r.status_code, r.json['skins'][0]['revision'], r.json['skins'][0]['label']), (200, 2, 'Neu'))
        self.assertEqual(self.call('PUT', '/' + skin, body=dict(self.design(label='Alt'), revision=1)).json['error'], 'conflict'); self.assertEqual(self.call('DELETE', '/' + skin).json['skins'], []); self.assertEqual(self.call('DELETE', '/' + skin).status_code, 200)

    def test_wiederholte_anfragen_wirken_einmal(self):
        key = str(uuid.uuid4()); a, b = (self.call('POST', body=self.design(), key=key) for _ in range(2)); self.assertEqual((a.status_code, b.status_code, a.json['skin_id']), (201, 200, b.json['skin_id'])); self.assertEqual(len(self.ids()), 1)
        put = lambda: self.call('PUT', '/' + a.json['skin_id'], body=dict(self.design(label='Neu'), revision=1)); self.assertEqual([put().json['skins'][0]['revision'] for _ in range(2)], [2, 2])

    def test_hoechstens_acht_auch_gleichzeitig(self):
        [self.make(label=f'D{i}') for i in range(6)]; out = []
        def go(): out.append(self.app.test_client().post('/v1/device/custom-skins', json=self.design(), headers={'Authorization': 'Bearer t1', 'Idempotency-Key': str(uuid.uuid4())}).status_code)
        t = [threading.Thread(target=go) for _ in range(6)]; [x.start() for x in t]; [x.join() for x in t]; self.assertEqual(sorted(out), [201, 201, 409, 409, 409, 409]); self.assertEqual(len(self.ids()), 8); self.assertEqual(self.call('POST', body=self.design()).json['error'], 'limit_reached'); self.make(2)

    def test_schreibgrenze(self):
        codes = [self.call('DELETE', '/custom_' + str(uuid.uuid4())).status_code for _ in range(61)]; self.assertEqual(codes, [200]*60 + [429]); self.assertEqual(self.call('GET').status_code, 200); self.now[0] += 3600; self.make()

    def test_revisionsabruf(self):
        a = self.call('GET'); tag = a.headers['ETag']; b = self.call('GET', **{'If-None-Match': tag}); self.assertEqual((b.status_code, b.data), (304, b'')); r = self.call('POST', body=self.design()); self.assertNotEqual(r.headers['ETag'], tag)
        self.assertEqual(self.call('GET', **{'If-None-Match': tag}).status_code, 200); self.assertEqual(self.call('GET', **{'If-None-Match': r.headers['ETag']}).status_code, 304); self.assertEqual(self.call('GET', token='x', **{'If-None-Match': tag}).status_code, 401)
        for x in (a, b, r): self.assertIn('no-store', x.headers['Cache-Control']); self.assertEqual(x.headers['Vary'], 'Authorization')

    def test_unbefugte_bekommen_keine_schreibsperre(self):
        lock = self.db(); lock.execute('BEGIN IMMEDIATE'); self.addCleanup(lock.close); self.assertEqual(self.call('POST', token='x', body=self.design()).status_code, 401); lock.rollback()


class Schalter(Base):
    enabled = False
    def test_aus_heisst_aus_und_behaelt_daten(self):
        self.assertEqual(self.call('GET').json, {'enabled': False}); self.assertEqual(self.call('POST', body=self.design()).status_code, 403); self.assertEqual(self.call('GET', token='x').status_code, 401); self.assertEqual(self.sql('SELECT COUNT(*) FROM custom_skins')[0][0], 0)

    def test_voreinstellung_ist_aus(self):
        with self.db() as con: before = con.execute("SELECT sql FROM sqlite_master WHERE name IN ('devices','customers','private_skin_grants') ORDER BY name").fetchall()
        app = Flask('x'); os.environ.pop('EPIMEDIAHUB_CUSTOM_SKINS', None); M.install_custom_skins(app, self.db); self.assertEqual(app.test_client().get('/v1/device/custom-skins', headers={'Authorization': 'Bearer t1'}).json, {'enabled': False})
        with self.db() as con: self.assertEqual([tuple(r) for r in before], [tuple(r) for r in con.execute("SELECT sql FROM sqlite_master WHERE name IN ('devices','customers','private_skin_grants') ORDER BY name")])

    def test_export_und_entfernen(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / 'custom_skins.py'), *a, '--db', str(self.file)], capture_output=True, text=True); self.assertEqual(json.loads(run('export').stdout), []); self.assertNotEqual(run('entfernen').returncode, 0); self.assertEqual(run('entfernen', '--bestaetigt').returncode, 0)
        self.assertEqual([r[0] for r in self.sql("SELECT name FROM sqlite_master WHERE name LIKE 'custom\\_skin%' ESCAPE '\\'")], []); self.assertEqual(self.sql('SELECT COUNT(*) FROM devices')[0][0], 3); self.assertEqual(json.loads(run('export').stdout), [])


if __name__ == '__main__': unittest.main()
