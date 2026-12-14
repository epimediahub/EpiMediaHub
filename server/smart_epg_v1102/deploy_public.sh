#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest -v
dest=/opt/epimediahub/smart-epg
cfg=/etc/epimediahub-smart-epg/config.json
state=/var/lib/epimediahub-smart-epg/snapshot.json
unit=epimediahub-smart-epg.service
timer=epimediahub-smart-epg-refresh.timer
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chmod 755 "$work"
python3 prepare_public.py > "$work/config.json"
chown root:epimedia-epg "$work/config.json"
chmod 640 "$work/config.json"
# Stage separately, as service user, without touching live configuration.
install -d -m 750 -o epimedia-epg -g epimedia-epg "$work/state"
runuser -u epimedia-epg -- python3 "$PWD/smart_epg.py" refresh --config "$work/config.json" --snapshot "$work/state/snapshot.json"
python3 - "$work/state/snapshot.json" <<'PY'
import json,sys,time
from collections import Counter
from smart_epg import resolve
s=json.load(open(sys.argv[1]))
n=Counter(resolve(s,sid,"",int(time.time()))["status"] for sid in s["stations"])
print("EPG:",dict(n),flush=True)
if not n["verified"]:raise SystemExit("Keine uebereinstimmenden Programme. Live-Dienst bleibt unveraendert.")
PY
backup="$dest/backup-$(date +%Y%m%d-%H%M%S)"
install -d -m 700 "$backup"
cp -a "$dest/smart_epg.py" "$backup/smart_epg.py"
cp -a "$cfg" "$backup/config.json"
if [ -f "$state" ]; then cp -a "$state" "$backup/snapshot.json"; fi
systemctl stop "$timer"
if systemctl is-active --quiet epimediahub-smart-epg-refresh.service; then
    systemctl start "$timer"
    echo "Regulaerer Refresh laeuft. Keine Aenderung."
    exit 1
fi
rollback() {
    cp -a "$backup/smart_epg.py" "$dest/smart_epg.py"
    cp -a "$backup/config.json" "$cfg"
    if [ -f "$backup/snapshot.json" ]; then cp -a "$backup/snapshot.json" "$state"; else rm -f "$state"; fi
    systemctl restart "$unit" || true
    systemctl start "$timer" || true
    echo "Rueckfallversion wiederhergestellt."
}
trap 'rollback; exit 1' ERR
install -m 644 -o root -g root smart_epg.py "$dest/smart_epg.py.new"
mv "$dest/smart_epg.py.new" "$dest/smart_epg.py"
install -m 640 -o root -g epimedia-epg "$work/config.json" "$cfg.new"
mv "$cfg.new" "$cfg"
install -m 640 -o epimedia-epg -g epimedia-epg "$work/state/snapshot.json" "$state.new"
mv "$state.new" "$state"
systemctl restart "$unit"
sleep 2
systemctl is-active --quiet "$unit"
curl -fsS --max-time 10 'https://api.epimediahub.com/v1/smart-epg?name=RTL' | python3 -c 'import json,sys; r=json.load(sys.stdin); print("RTL:",r["status"],r.get("verification",""))'
systemctl enable --now "$timer"
trap - ERR
echo "EPG aktiv auf Port 8793. Backup: $backup"
