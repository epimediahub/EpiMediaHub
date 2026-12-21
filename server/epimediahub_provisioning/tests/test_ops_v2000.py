import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ops_v2000 import snapshot, verify, monitor

class ProvisioningOperationsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "provisioning.db"
        self.connection = sqlite3.connect(self.db)
        self.addCleanup(self.connection.close)
        self.connection.execute("PRAGMA journal_mode=WAL")
        for table in ("customers","activations","devices","pairings"):
            self.connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY)")
        self.connection.execute("INSERT INTO customers VALUES(42)")
        self.connection.commit()
    def test_backup_includes_wal_and_never_overwrites(self):
        target = self.root / "copy.db"
        snapshot(self.db,target)
        verify(target)
        with sqlite3.connect(target) as con:
            self.assertEqual(con.execute("SELECT id FROM customers").fetchone(),(42,))
        self.assertEqual(target.stat().st_mode & 0o777,0o600)
        with self.assertRaises(FileExistsError):
            snapshot(self.db,target)
        restored = self.root / "restored.db"
        snapshot(target,restored)
        verify(restored)
    def test_monitor_reports_absent_database_and_backup(self):
        self.assertFalse(monitor(self.root/"missing.db",None,30,1)["ok"])
        self.assertFalse(monitor(self.db,self.root/"missing.db",30,1)["ok"])
        self.assertFalse((self.root/"missing.db").exists())
    def test_monitor_checks_fresh_backup(self):
        target=self.root/"backup.db"
        snapshot(self.db,target)
        self.assertTrue(monitor(self.db,target,30,1)["ok"])
        os.utime(target,(1,1))
        self.assertFalse(monitor(self.db,target,30,1)["ok"])
    def test_no_partial_output_on_bad_schema(self):
        invalid=self.root/"invalid.db"
        with sqlite3.connect(invalid) as con:
            con.execute("CREATE TABLE unrelated(x)")
        target=self.root/"bad-copy.db"
        with self.assertRaises(ValueError):
            snapshot(invalid,target)
        self.assertFalse(target.exists())

if __name__=="__main__":
    unittest.main()
