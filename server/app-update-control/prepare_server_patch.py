"""Generate a small reviewed overlay from a *current* provisioning installation.
Never edit the input directory, restart anything, or ship old dashboard source.
"""
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
MARKER = "# EpiMediaHub central update control"

def prepare(source, dest):
    if dest.exists():
        raise ValueError("Choose a new, empty staging directory")
    wsgi=source/"wsgi.py"
    if not wsgi.is_file(): raise ValueError("Missing current wsgi.py")
    content=wsgi.read_text()
    if MARKER in content:
        raise ValueError("Already integrated: review actual deployed version first")
    if not re.search(r"^from app import .*\bapp\b.*\bdb\b",content,re.M):
        raise ValueError("Unsupported WSGI entry point")
    if re.search(r"install_dashboard_v080\(app,\s*db\)",content):
        template=source/"templates/dashboard_v080.html"
    else:
        template=source/"templates/dashboard.html"
    if not template.is_file():raise ValueError("Missing active admin template")
    html=template.read_text()
    if "/admin/app-updates" in html:raise ValueError("Existing update link: review")
    # Prefer the newer dashboard's established navigation. Fail closed if its
    # actual template differs instead of overwriting its custom design.
    anchors=[r'(<div class="hierarchy-topbar-actions"[^>]*>)',
             r'(<(?:nav|div) class="(?:topbar-actions|nav-actions|header-actions)"[^>]*>)']
    for anchor in anchors:
        matches=list(re.finditer(anchor,html))
        if len(matches)==1:
            pos=matches[0].end()
            html=html[:pos]+'\n    <a class="button button-ghost" href="/admin/app-updates">App-Updates</a>'+html[pos:]
            break
    else:
        raise ValueError("Navigation anchor not found in current dashboard; integrate link manually")
    dest.mkdir(parents=True)
    (dest/"templates").mkdir()
    (dest/"wsgi.py").write_text(content.rstrip()+"\n\n"+MARKER+
        "\nfrom update_control import install as install_update_control\ninstall_update_control(app, db)\n")
    (dest/"templates"/template.name).write_text(html)
    shutil.copyfile(HERE/"update_control.py",dest/"update_control.py")
    shutil.copyfile(HERE/"app_update_control.html",dest/"templates/app_update_control.html")
    print("Staged 4 files. Review changes and run tests on current deployment before installing.")

if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("Usage: prepare_server_patch.py CURRENT_PROVISIONING_DIR NEW_STAGING_DIR")
    prepare(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
