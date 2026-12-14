"""Integration with EpiMediaHub provisioning, receiver_sync, dashboard v080 and CSRF."""
import os
from pathlib import Path
import tempfile
import unittest

temp = tempfile.TemporaryDirectory()
os.environ.update(EPIMEDIAHUB_DATA_DIR=temp.name, EPIMEDIAHUB_SECRET_KEY="test-dashboard-only",
                  EPIMEDIAHUB_SECURE_COOKIES="0")
import app as core
if core.DB_PATH.resolve().parent != Path(temp.name).resolve():
    raise RuntimeError("Tests require an isolated temporary database")
from wsgi import app
from simple_mode_v1100 import install
install(app, core.db)
install(app, core.db)
app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)


class TestDeviceMode(unittest.TestCase):
    def setUp(self):
        with core.db() as con:
            con.execute("DELETE FROM devices")
            con.execute("DELETE FROM customers WHERE name LIKE 'Tester%'")
            for name in ("Tester A", "Tester B"):
                con.execute("INSERT INTO customers(name,created_at) VALUES(?,?)", (name, core.iso(core.utcnow())))
            self.owner, self.other = [r[0] for r in con.execute("SELECT id FROM customers WHERE name LIKE 'Tester%' ORDER BY id")]
            for index, platform in enumerate(("android", "firetv", "enigma2"), 1):
                con.execute("""INSERT INTO devices(id,customer_id,device_id,platform,session_token_hash,created_at)
                             VALUES(?,?,?,?,?,?)""",
                            (index, self.owner, "test-" + str(index), platform, core.digest("test-token-" + str(index)), core.iso(core.utcnow())))
        self.device = app.test_client()
        self.admin = app.test_client()
        with self.admin.session_transaction() as state:
            state["admin"] = True
        self.page = self.admin.get("/admin").get_data(as_text=True)
        with self.admin.session_transaction() as state:
            self.csrf = state["_dashboard_csrf"]

    def set_mode(self, policy="on", revision=0, device=1, **values):
        return self.admin.post(f"/admin/devices/{device}/simple-mode",
            data=dict(dict(policy=policy, revision=revision, owner=self.owner, _dashboard_csrf=self.csrf), **values))

    def sync(self, device=1, report=None):
        headers = {"Authorization": f"Bearer test-token-{device}"}
        if report is None:
            return self.device.get("/v1/device/config?version=1", headers=headers)
        return self.device.post("/v1/device/sync-result", json=report, headers=headers)

    def ack(self, revision, enabled, config=1, device=1):
        return self.sync(device, {"status": "ok", "config_version": config,
                                  "simple_mode": {"revision": revision, "enabled": enabled}})

    def test_routes_and_browser_controls(self):
        self.assertIn("POST", self.admin.options("/admin/devices/0/simple-mode").headers["Allow"])
        self.assertEqual(self.admin.get("/admin/devices/1/simple-mode").status_code, 405)
        form = self.page.split('action="/admin/devices/1/simple-mode"', 1)[1].split('</form>', 1)[0]
        self.assertIn('name="_dashboard_csrf"', form)
        self.assertIn('name="owner"', form)
        self.assertIn('name="revision"', form)
        self.assertIn('value="local" selected', form)
        self.assertIn("VPN 1 Jahr", self.page)
        self.assertEqual(self.device.get("/v1/device/config").status_code, 401)
        self.assertEqual(self.sync().headers['Cache-Control'], "no-store, private")

    def test_device_isolation_and_old_clients(self):
        self.assertIn('id="simple-mode-1"', self.page)
        self.assertIn('id="simple-mode-2"', self.page)
        self.assertNotIn('id="simple-mode-3"', self.page)
        self.sync()  # Existing receiver_sync acknowledges the applied playlist on its first GET.
        before = self.sync().json
        self.assertEqual(self.set_mode().status_code, 303)
        after = self.sync().json
        self.assertEqual(after.pop("simple_mode"), {"revision": 1, "policy": "on"})
        self.assertEqual(before.pop("simple_mode"), {"revision": 0, "policy": "local"})
        self.assertEqual(before, after)
        self.assertEqual(self.sync(2).json["simple_mode"]["policy"], "local")
        self.assertNotIn("simple_mode", self.sync(3).json)
        self.assertEqual(self.sync(1, {"status": "ok", "config_version": 1}).status_code, 200)
        self.assertIn("Bestätigung ausstehend", self.admin.get("/admin").text)

    def test_feedback_and_return_to_local(self):
        self.set_mode()
        self.ack(1, True)
        self.assertIn("Gerät meldet Ein", self.admin.get("/admin").text)
        self.assertEqual(self.set_mode("off", 1).status_code, 303)
        self.ack(1, True)
        self.ack(2, True)
        self.ack(2, "false")
        self.ack(2, False, 8)
        self.assertIn("Bestätigung ausstehend", self.admin.get("/admin").text)
        self.ack(2, False)
        self.assertIn("Gerät meldet Aus", self.admin.get("/admin").text)
        self.set_mode("local", 2)
        self.ack(3, True)
        self.assertEqual(self.sync().json["simple_mode"], {"revision": 3, "policy": "local"})
        self.assertIn("Gerät meldet Ein", self.admin.get("/admin").text)

    def test_admin_only_and_conflict(self):
        self.assertEqual(self.set_mode(_dashboard_csrf="bad").status_code, 403)
        self.assertEqual(self.set_mode("other").status_code, 400)
        self.assertEqual(self.set_mode(device=3).status_code, 404)
        self.assertEqual(self.set_mode().status_code, 303)
        self.assertEqual(self.set_mode("off").status_code, 409)
        with self.admin.session_transaction() as state:
            state.pop("admin")
            state["reseller_id"] = 1
        self.assertEqual(self.set_mode("off", 1).status_code, 403)
        self.assertEqual(self.sync(99).status_code, 401)

    def test_disabled_and_reassigned(self):
        self.set_mode()
        self.ack(1, True)
        with core.db() as con:
            con.execute("UPDATE devices SET enabled=0 WHERE id=1")
        self.assertEqual(self.sync().status_code, 401)
        self.assertEqual(self.set_mode("off", 1).status_code, 404)
        with core.db() as con:
            con.execute("UPDATE devices SET enabled=1, customer_id=? WHERE id=1", (self.other,))
        self.assertEqual(self.sync().json["simple_mode"], {"revision": 2, "policy": "local"})
        self.assertEqual(self.set_mode("on", 2).status_code, 409)
        self.assertNotIn("Gerät meldet Ein", self.admin.get("/admin").text)

    def test_local_changes_and_idempotent_save(self):
        self.assertEqual(self.set_mode("local").status_code, 303)
        self.assertEqual(self.sync().json["simple_mode"]["revision"], 0)
        self.ack(0, False)
        self.assertIn("Gerät meldet Aus", self.admin.get("/admin").text)
        self.ack(0, True)
        self.assertIn("Gerät meldet Ein", self.admin.get("/admin").text)
        self.assertEqual(self.set_mode().status_code, 303)
        self.assertEqual(self.set_mode("on", 1).status_code, 303)
        self.assertEqual(self.sync().json["simple_mode"]["revision"], 1)


if __name__ == "__main__":
    unittest.main()
