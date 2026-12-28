import tempfile
import unittest
from pathlib import Path
from prepare_epicare import prepare
class PrepareTests(unittest.TestCase):
    def test_additive_known_overlay(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)/"live";root.mkdir();(root/"templates").mkdir();(root/"static").mkdir()
            wsgi="from app import app, db\ninstall_update_control(app, db)\n"
            html='<nav><a class="button" href="/admin/app-updates">App-Updates</a></nav>'
            (root/"wsgi.py").write_text(wsgi);(root/"templates/dashboard.html").write_text(html)
            stage=Path(work)/"stage"
            prepare(root,Path(__file__).parent,stage)
            self.assertEqual((root/"wsgi.py").read_text(),wsgi)
            self.assertEqual((root/"templates/dashboard.html").read_text(),html)
            self.assertIn("install_epicare(app, db)",(stage/"wsgi.py").read_text())
            self.assertIn('href="/admin/epicare"',(stage/"templates/dashboard.html").read_text())
            self.assertIn("from .store import",(stage/"epicare_service/routes.py").read_text())
            self.assertTrue((stage/"static/epicare_alerts.js").is_file())
            with self.assertRaises(ValueError):prepare(root,Path(__file__).parent,stage)
    def test_unknown_baseline_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)/"live";root.mkdir()
            (root/"wsgi.py").write_text("from app import app, db\n")
            with self.assertRaises(ValueError):prepare(root,Path(__file__).parent,Path(work)/"stage")
