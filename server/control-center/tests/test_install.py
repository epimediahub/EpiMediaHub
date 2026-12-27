"""Installation: Schutz vor abweichenden Live-Dateien, Abschalter, Rückbau. Jeder Fall läuft in eigenem Prozess."""
import os, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path
import isolated as I


def run(code, **env):
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=Path(__file__).parent, env={**os.environ, **env}, capture_output=True, text=True, timeout=300)
    if r.returncode: raise AssertionError(r.stderr[-1500:])
    return r.stdout


class Install(unittest.TestCase):
    def test_modified_live_template_is_kept_and_reported(self):
        out = run("""
            import os, isolated as I
            original = I.assemble
            def changed(*a):
                app, stubs = original(*a); p = app/'templates/credits_v120.html'; p.write_text(p.read_text() + '<!-- LIVE-ANPASSUNG -->'); return app, stubs
            I.assemble = changed
            app = I.boot(os.environ['EPI_HANDOFF']); I.seed(app); a = I.login(app, 'admin')
            print('LIVE-ANPASSUNG' in a.get('/admin/credits').get_data(as_text=True), 'credits_v120.html' in a.get('/admin/system').get_data(as_text=True))""")
        self.assertIn("True True", out)

    def test_live_diagnostics_is_renderable_and_admin_only(self):
        out = run("""
            import os, isolated as I
            app = I.boot(os.environ['EPI_HANDOFF']); I.seed(app)
            admin = I.login(app,'admin'); reseller = I.login(app,'A')
            admin_ok=admin.get('/admin/diagnostics').status_code==200
            denied=(302,303,401,403)
            print(admin_ok, reseller.get('/admin/diagnostics').status_code in denied,
                  app.test_client().get('/admin/diagnostics').status_code in denied)""")
        self.assertIn("True True True",out)

    def test_modified_diagnostics_preserved_byte_for_byte(self):
        out = run("""
            import os, isolated as I
            from pathlib import Path
            original=I.assemble
            def modified(*args, **kwargs):
                app,stubs=original(*args,**kwargs)
                diag=app/'templates/dashboard_diagnostics.html'
                diag.write_text(diag.read_text()+'<!-- ORIGINAL-LIVE-DIAG -->')
                modified.expected=diag.read_text()
                return app,stubs
            I.assemble=modified
            app=I.boot(os.environ['EPI_HANDOFF']); I.seed(app); admin=I.login(app,'admin')
            actual=app.jinja_env.loader.get_source(app.jinja_env,'dashboard_diagnostics.html')[0]
            print(actual==modified.expected,
                  'dashboard_diagnostics.html' in admin.get('/admin/system').get_data(as_text=True))""")
        self.assertIn("True True",out)

    def test_switch_off_restores_previous_dashboard_without_deployment(self):
        out = run("""
            import os, isolated as I
            app = I.boot(os.environ['EPI_HANDOFF']); I.seed(app); a = I.login(app, 'admin'); d = app.test_client()
            print('hierarchy-topbar' in a.get('/admin').get_data(as_text=True), a.get('/admin/support').status_code, I.hello(d, 'A1').status_code)""", EPIMEDIAHUB_CONTROL_CENTER="0")
        self.assertIn("True 404 200", out)

    def test_old_code_runs_on_database_after_rollback(self):
        root = tempfile.mkdtemp()
        run("""
            import os, isolated as I
            app = I.boot(os.environ['EPI_HANDOFF'], root=os.environ['R']); I.seed(app); d = app.test_client()
            s = app.extensions['control_center'].store; s.set_flag('support', True); I.hello(d, 'A1'); I.report(d, 'A1')""", R=root)
        out = run("""
            import os, shutil, isolated as I
            from pathlib import Path
            r = Path(os.environ['R'])
            [shutil.rmtree(r/n, ignore_errors=True) for n in ('app', 's1', 's2', 's3', 'stubs')]
            data = r/'data'; keep = r/'keep'; data.rename(keep)
            app, stubs = I.assemble(os.environ['EPI_HANDOFF'], r, control_center=False); keep.rename(data)
            import sys; sys.path[:0] = [str(app), str(stubs)]
            os.environ.update(EPIMEDIAHUB_DATA_DIR=str(data), EPIMEDIAHUB_ADMIN_PASSWORD='test-admin-passwort', EPIMEDIAHUB_SECRET_KEY='x' * 40, EPIMEDIAHUB_SECURE_COOKIES='0')
            import wsgi; a = I.login(wsgi.app, 'admin'); print(a.get('/admin').status_code, a.get('/admin/epicare').status_code)""", R=root)
        self.assertIn("200 200", out)

    def test_preparation_refuses_unknown_or_repeated_installation(self):
        with tempfile.TemporaryDirectory() as t:
            app, _ = I.assemble(os.environ["EPI_HANDOFF"], t)
            prep = I._load(I.PKG / "tools/prepare_control_center.py", "again")
            with self.assertRaises(SystemExit): prep.prepare(app, Path(t) / "neu")
            with self.assertRaises(SystemExit): prep.prepare(Path(t), Path(t) / "neu2")


if __name__ == "__main__":
    unittest.main()
