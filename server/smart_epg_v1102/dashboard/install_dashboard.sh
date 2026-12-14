#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT=/opt/epimediahub/provisioning
DASH="$ROOT/templates/dashboard_v080.html"
WSGI="$ROOT/wsgi.py"
test "$(id -u)" = 0
test "$(systemctl show epimediahub-provisioning -p WorkingDirectory --value)" = "$ROOT"
test -f "$DASH" && test -f "$WSGI"
test ! -L "$DASH" && test ! -L "$WSGI"
test ! -e "$ROOT/epi_epg_status.py"
test ! -e "$ROOT/templates/epi_epg_status.html"
python3 -m py_compile dashboard_summary.py epi_epg_status.py
python3 - "$DASH" "$WSGI" <<'PY'
import sys,pathlib
d,w=map(pathlib.Path,sys.argv[1:])
assert d.read_text().count('<main class="hierarchy-shell">')==1,"Dashboard anchor differs; no changes"
assert 'from app import app' in w.read_text(),"WSGI app anchor missing"
assert 'epi_epg_status' not in w.read_text(),"Already installed"
PY
systemctl is-active --quiet epimediahub-provisioning
curl -fsS --max-time 5 http://127.0.0.1:8787/health >/dev/null
install -m 644 dashboard_summary.py /opt/epimediahub/smart-epg/dashboard_summary.py
install -m 644 epimediahub-epg-health.service epimediahub-epg-health.timer /etc/systemd/system/
systemctl daemon-reload
systemctl start epimediahub-epg-health.service
python3 - <<'PY'
import json
s=json.load(open("/var/lib/epimediahub-epg-health/status.json"))
assert s["total"]>0
print("EPG:",s["verified"],"bestaetigt,",s["conflict"],"Konflikte")
PY
systemctl enable --now epimediahub-epg-health.timer
backup=$(mktemp -d /var/backups/epi-epg-dashboard.XXXXXXXX)
cp -a "$DASH" "$backup/dashboard_v080.html"
cp -a "$WSGI" "$backup/wsgi.py"
rollback(){
    cp -a "$backup/dashboard_v080.html" "$DASH"
    cp -a "$backup/wsgi.py" "$WSGI"
    rm -f "$ROOT/epi_epg_status.py" "$ROOT/templates/epi_epg_status.html"
    systemctl restart epimediahub-provisioning || true
    systemctl disable --now epimediahub-epg-health.timer || true
    echo "Dashboard wiederhergestellt: $backup"
}
trap 'rollback; exit 1' ERR
install -m 644 epi_epg_status.py "$ROOT/epi_epg_status.py"
install -m 644 epi_epg_status.html "$ROOT/templates/epi_epg_status.html"
python3 - "$DASH" "$WSGI" <<'PY'
import sys,pathlib,os,tempfile
d,w=map(pathlib.Path,sys.argv[1:])
def put(path,data):
    st=path.stat()
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd,"w") as f:f.write(data)
    os.chown(tmp,st.st_uid,st.st_gid);os.chmod(tmp,st.st_mode&0o777)
    os.replace(tmp,path)
anchor='<main class="hierarchy-shell">'
put(d,d.read_text().replace(anchor,anchor+'\n  {% include "epi_epg_status.html" %}',1))
put(w,w.read_text()+'\nfrom epi_epg_status import install as install_epi_epg_status\ninstall_epi_epg_status(app)\n')
PY
python3 -m py_compile "$WSGI"
systemctl restart epimediahub-provisioning
ok=0
for i in $(seq 1 15); do
    if curl -fsS --max-time 3 http://127.0.0.1:8787/health >/dev/null 2>&1; then ok=1;break;fi
    sleep 1
done
test "$ok" = 1
# Unauthenticated admin route must still redirect rather than expose the dashboard.
code=$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/admin)
case "$code" in 301|302|303|307|308|401|403) ;; *) echo "Unexpected admin response: $code";false;; esac
trap - ERR
echo "EPG-Dashboard installiert. Backup: $backup"
