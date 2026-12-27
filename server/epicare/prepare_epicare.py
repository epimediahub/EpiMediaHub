"""Generate an additive overlay against the *current* provisioning deployment.
No source database writes and no restart. Called by the checked installer.
"""
from pathlib import Path
import re
import shutil

MARKER="# EpiMediaHub EpiCare 2.1"
PY=("store.py","signatures.py","routes.py")
TEMPLATES=("epicare_dashboard.html","epicare_help.html")
STATIC=("epicare_alerts.js","epicare_help.js")
INIT='''from pathlib import Path
import os
from .store import Store
from .signatures import EnvelopeSigner
from .routes import install

def install_epicare(app, db):
    from update_control import authenticate
    directory=Path(os.environ.get("EPIMEDIAHUB_DATA_DIR","/var/lib/epimediahub"))/"epicare"
    store=Store(directory/"epicare.db")
    store.prune()
    signer=EnvelopeSigner.load(directory/"signer.pem")
    install(app, db, store, signer, authenticate)
'''

def prepare(source,package,dest):
    if dest.exists():raise ValueError("Staging directory already exists")
    wsgi=source/"wsgi.py"
    if not wsgi.is_file() or wsgi.is_symlink():raise ValueError("Unexpected WSGI")
    text=wsgi.read_text()
    if MARKER in text or not re.search(r"^from app import .*\bapp\b.*\bdb\b",text,re.M):
        raise ValueError("Review WSGI baseline (already installed or unknown)")
    if len(re.findall(r"^install_update_control\(app,\s*db\)\s*$",text,re.M))!=1:
        raise ValueError("Verified update-control integration not present")
    template=source/"templates"/("dashboard_v080.html" if re.search(r"install_dashboard_v080\(app,\s*db\)",text) else "dashboard.html")
    if not template.is_file() or template.is_symlink():raise ValueError("Unknown dashboard template")
    html=template.read_text()
    if "/admin/epicare" in html:raise ValueError("EpiCare link already present")
    matches=list(re.finditer(r'(<a\b[^>]*\bhref=["\']/admin/app-updates["\'][^>]*>.*?</a>)',html,re.S))
    if len(matches)!=1:raise ValueError("Expected existing App-Updates navigation link")
    pos=matches[0].end()
    html=html[:pos]+'\n    <a class="button button-ghost" href="/admin/epicare">EpiCare</a>'+html[pos:]
    if (source/"epicare_service").exists():raise ValueError("Existing EpiCare service; use a reviewed upgrade instead")
    for f in TEMPLATES+STATIC:
        if (source/("templates" if f in TEMPLATES else "static")/f).exists():raise ValueError("Existing asset: "+f)
    dest.mkdir(parents=True)
    for name in ("templates","static","epicare_service"):(dest/name).mkdir()
    (dest/"wsgi.py").write_text(text.rstrip()+"\n\n"+MARKER+"\nfrom epicare_service import install_epicare\ninstall_epicare(app, db)\n")
    (dest/"templates"/template.name).write_text(html)
    (dest/"epicare_service"/"__init__.py").write_text(INIT)
    for f in PY:
        code=(package/f).read_text()
        # Isolate all EpiCare modules from the live application's generic modules.
        code=code.replace("from store import ","from .store import ").replace("from signatures import ","from .signatures import ")
        (dest/"epicare_service"/f).write_text(code)
    for f in TEMPLATES:shutil.copyfile(package/f,dest/"templates"/f)
    for f in STATIC:shutil.copyfile(package/f,dest/"static"/f)
    for p in (dest/"epicare_service").glob("*.py"):compile(p.read_text(),str(p),"exec")
    compile((dest/"wsgi.py").read_text(),"wsgi.py","exec")
    return template.relative_to(source)
