"""SQLite regression tests for the handoff hardening.

Uses the real EpiCare Store and update-control overlay. If Flask is absent,
only its request-context symbols are substituted; no HTTP routes are tested.
Set EPI_HANDOFF to the original handoff directory.
"""
import contextlib
import importlib.util
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SERVER = Path(os.environ["EPI_HANDOFF"]) / "02_current_repo_overlays/server"
sys.path.insert(0, str(HERE))
if importlib.util.find_spec("flask") is None:
    flask = types.ModuleType("flask")
    flask.g = {}
    flask.has_request_context = lambda: False
    sys.modules["flask"] = flask

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

live = os.environ.get("EPI_LIVE_SOURCE")
care = load("regression_care", Path(live) / "epicare_service/store.py" if live else SERVER / "epicare/store.py")
updates = load("regression_updates", Path(live) / "update_control.py" if live else SERVER / "app-update-control/update_control.py")
from control_center.support_store import SupportStore, NotFound

NOW = 1798387200
CASE = "a" * 32
CMD = "b" * 32
STAMP = "2026-12-27T12:00:00Z"


class Regression(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        with self.db() as c:
            c.executescript("""
              CREATE TABLE customers(id INTEGER PRIMARY KEY,name TEXT,enabled INTEGER,reseller_id INTEGER);
              CREATE TABLE devices(id INTEGER PRIMARY KEY,device_id TEXT,customer_id INTEGER,enabled INTEGER);
              CREATE TABLE resellers(id INTEGER PRIMARY KEY,enabled INTEGER);
              CREATE TABLE pairings(id INTEGER PRIMARY KEY,device_id TEXT,customer_id INTEGER,claimed_at TEXT);
              CREATE TABLE activations(id INTEGER PRIMARY KEY,device_id TEXT,customer_id INTEGER,created_at TEXT,redeemed_at TEXT);
              CREATE TABLE audit_log(id INTEGER PRIMARY KEY,actor_type TEXT,actor_id INTEGER,action TEXT,entity_type TEXT,entity_id INTEGER,detail_json TEXT,created_at TEXT);
              CREATE TABLE license_subjects(id INTEGER PRIMARY KEY,current_device_id TEXT);
              CREATE TABLE lifetime_licenses(id INTEGER PRIMARY KEY,subject_id INTEGER,reseller_id INTEGER,customer_id INTEGER,activated_device_id TEXT,status TEXT);
              INSERT INTO resellers VALUES(1,1),(2,1);
              INSERT INTO customers VALUES(1,'A',1,1),(2,'B',1,1),(3,'C',1,2),(4,'Direct',1,NULL);
              INSERT INTO devices VALUES(1,'D',1,1);
              INSERT INTO license_subjects VALUES(1,'D');
              INSERT INTO lifetime_licenses VALUES(1,1,1,1,'D','ACTIVE');
            """)
            updates.migrate(c)
        self.store = care.Store(self.root / "epicare.db", clock=lambda: NOW)
        self.support = SupportStore(self.store, self.db, care.validate_command)
        with self.store.tx() as c:
            c.execute("""INSERT INTO cc_cases(id,device,customer,issue,diag,status,level,reseller,route_reason,created,updated)
                         VALUES(?,1,1,'app_error','{}','new',1,1,'seller_and_owner',?,?)""", (CASE,NOW,NOW))
        self.support.set_permission(1, ["diagnose"], 2110)

    @contextlib.contextmanager
    def db(self):
        with sqlite3.connect(self.root / "provisioning.db") as c:
            c.row_factory = sqlite3.Row
            yield c

    def recommend(self):
        self.support.offer_update(CASE, 1, updates.campaign)
        with self.db() as c:
            self.assertEqual(updates.effective(c, 1, 1, 2100, NOW)["mode"], "optional")

    def test_admin_global_required_wins_after_reseller_optional(self):
        self.recommend()
        with self.db() as c:
            updates.campaign(c, "global", [], "required", 2120, 24, NOW, confirmed=True)
        self.support.withdraw_updates()
        with self.db() as c:
            result = updates.effective(c, 1, 1, 2100, NOW)
            self.assertEqual((result["mode"], result["target_build"]), ("required", 2120))

    def test_admin_customer_off_wins(self):
        self.recommend()
        with self.db() as c:
            updates.campaign(c, "customer", [1], "off", 0, 24, NOW)
        self.support.withdraw_updates()
        with self.db() as c:
            self.assertEqual(updates.effective(c, 1, 1, 2100, NOW)["mode"], "off")

    def test_changed_authorized_build_revokes_previous_recommendation(self):
        self.recommend()
        self.support.set_permission(1, ["diagnose"], 2120)
        self.support.withdraw_updates()
        with self.db() as c:
            self.assertEqual(updates.effective(c, 1, 1, 2100, NOW)["mode"], "off")

    def test_device_moves_within_reseller_revoke_old_case(self):
        self.recommend()
        with self.store.tx() as c:
            c.execute("INSERT INTO commands(id,device,action,params,status,created,expires) VALUES(?,1,'diagnose','{}','queued',?,?)",(CMD,NOW,NOW+3600))
            c.execute("INSERT INTO cc_commands VALUES(?,?,1,1,?)",(CMD,CASE,NOW))
        with self.db() as c:
            c.execute("UPDATE devices SET customer_id=2 WHERE id=1")
        self.assertEqual(self.support.revalidate_device(1), 1)
        self.support.withdraw_updates()
        with self.db() as c:
            self.assertEqual(updates.effective(c, 1, 2, 2100, NOW)["mode"], "off")
        with self.store.tx() as c:
            self.assertEqual(c.execute("SELECT status FROM commands WHERE id=?", (CMD,)).fetchone()[0], "cancelled")

    def test_unlinked_activation_at_same_time_is_not_proof(self):
        with self.db() as c:
            c.execute("DELETE FROM lifetime_licenses")
            c.executemany("INSERT INTO activations VALUES(?,?,1,?,?)",[(1,'D',STAMP,STAMP),(2,'E',STAMP,STAMP)])
            c.execute("INSERT INTO audit_log VALUES(1,'reseller',1,'create','activation',NULL,'{\"customer_id\":1}',?)", (STAMP,))
        self.support.record_origins()
        self.assertEqual(self.support.route(1).reason, "no_licence")

    def test_exact_activation_audit_id_assigns_reseller(self):
        with self.db() as c:
            c.execute("DELETE FROM lifetime_licenses")
            c.execute("INSERT INTO activations VALUES(1,'D',1,?,?)",(STAMP,STAMP))
            c.execute("INSERT INTO audit_log VALUES(1,'reseller',1,'create','activation',1,'{\"customer_id\":1}',?)", (STAMP,))
        self.support.record_origins()
        self.assertEqual(self.support.route(1).reseller, 1)

    def test_wrong_reseller_cannot_open_case(self):
        with self.db() as con, self.store.tx() as c:
            with self.assertRaises(NotFound):
                self.support._case(c, con, CASE, 2)

    def test_direct_customer_goes_to_admin(self):
        with self.db() as c:
            c.execute("DELETE FROM lifetime_licenses")
            c.execute("UPDATE devices SET customer_id=4")
        self.assertEqual(self.support.route(1).reason, "direct")

if __name__ == "__main__":
    unittest.main()
