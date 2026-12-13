from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import install


class Deployment(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "templates").mkdir()
        for rel, text in {
            "wsgi.py": "# local customization\ninstall_dashboard_security(app)\n",
            install.DASHBOARD: '<section>\n<button data-open-dialog="rename-device-{{ device.id }}">test</button>\n</section>',
            "app.py": "", "dashboard_security.py": "",
            "receiver_sync.py": "# /v1/device/config /v1/device/sync-result"
        }.items():
            (self.root / rel).write_text(text)
        self.db = self.root / "database.sqlite"
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE sample(val)")
            con.execute("INSERT INTO sample VALUES(42)")
        self.backups = self.root / "backup"

    def test_apply_and_repeat(self):
        with patch.object(install, "restart") as restart, patch.object(install, "health"):
            for _ in range(2):
                install.apply(self.root, self.db, self.backups, install.plan(self.root))
            self.assertEqual(restart.call_count, 1)
        self.assertIn("# local customization", (self.root / "wsgi.py").read_text())
        self.assertEqual((self.root / install.DASHBOARD).read_text().count(install.INCLUDE), 1)
        with sqlite3.connect(next(self.backups.glob("*/provisioning.db"))) as restored:
            self.assertEqual(restored.execute("SELECT val FROM sample").fetchone()[0], 42)

    def test_failed_health_restores_only_code(self):
        original = (self.root / "wsgi.py").read_bytes()
        def health(installed):
            if installed:
                with sqlite3.connect(self.db) as con:
                    con.execute("INSERT INTO sample VALUES(43)")
                raise RuntimeError("test")
        with patch.object(install, "restart"), patch.object(install, "health", health):
            with self.assertRaisesRegex(RuntimeError, "zurückgenommen"):
                install.apply(self.root, self.db, self.backups, install.plan(self.root))
        self.assertEqual(original, (self.root / "wsgi.py").read_bytes())
        self.assertFalse((self.root / "simple_mode_v1100.py").exists())
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sample").fetchone()[0], 2)

    def test_mobile_update_without_second_database_backup(self):
        for rel, data in install.plan(self.root).items():
            (self.root / rel).write_bytes(data)
        old = install.asset("simple_mode_v1100.html")
        (self.root / install.CARD).write_bytes(old)
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE simple_mode_v1100(policy,revision,reported)")
            con.execute("INSERT INTO simple_mode_v1100 VALUES('on',8,1)")
        files = install.plan(self.root)
        self.assertEqual(list(files), [install.CARD])
        with patch.object(install, "health"), patch.object(install, "restart") as restart, \
                patch.object(install, "backup_database") as backup:
            install.apply(self.root, self.db, self.backups, files, card_only=True)
            restart.assert_called_once()
            backup.assert_not_called()
        self.assertEqual(install.plan(self.root), {})
        self.assertEqual(next(self.backups.glob("*/" + install.CARD)).read_bytes(), old)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT * FROM simple_mode_v1100").fetchone(), ("on", 8, 1))

    def test_mobile_only_rejects_an_uninstalled_server(self):
        with patch.object(install, "restart") as restart:
            with self.assertRaisesRegex(RuntimeError, "Erstinstallation"):
                install.apply(self.root, self.db, self.backups, install.plan(self.root), card_only=True)
            restart.assert_not_called()
        self.assertFalse((self.root / install.CARD).exists())

    def test_unrecognized_card_is_preserved(self):
        card = self.root / install.CARD
        card.write_text("custom")
        with self.assertRaisesRegex(RuntimeError, "individuell"):
            install.plan(self.root)
        self.assertEqual(card.read_text(), "custom")

    def test_backup_copies_committed_wal_pages(self):
        self.backups.mkdir()
        with sqlite3.connect(self.db) as src:
            src.execute("PRAGMA journal_mode=WAL")
            src.execute("INSERT INTO sample VALUES(52)")
            src.commit()
            install.backup_database(self.db, self.backups)
            with sqlite3.connect(self.backups / "provisioning.db") as dst:
                self.assertEqual(dst.execute("SELECT SUM(val) FROM sample").fetchone()[0], 94)
            self.assertEqual(src.execute("SELECT COUNT(*) FROM sample").fetchone()[0], 2)

    def test_unknown_template_left_alone(self):
        (self.root / install.DASHBOARD).write_text("unfamiliar")
        with self.assertRaises(RuntimeError):
            install.plan(self.root)
        self.assertEqual((self.root / install.DASHBOARD).read_text(), "unfamiliar")


if __name__ == "__main__":
    unittest.main()
