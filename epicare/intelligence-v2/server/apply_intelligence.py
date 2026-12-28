#!/usr/bin/env python3
"""Stage only; apply on an isolated copy of *current* provisioning source.
No restart, backup deletion, production edits, enablement, or deployment."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); here=Path(__file__).resolve().parent
assert root != Path("/opt/epimediahub/provisioning"), "Live deployment forbidden"
cc=root/"control_center"; ec=root/"epicare_service"
staged={}
def edit(p,old,new):
    s=staged.get(p,p.read_text()); n=s.count(old)
    if n!=1: raise RuntimeError(f"Unexpected preimage {p.name}: {old[:90]} ({n})")
    staged[p]=s.replace(old,new,1)
edit(cc/"__init__.py",
    "    install_domain_switch(app, db)",
    "    install_domain_switch(app, db)\n\n    from .intelligence_routes import install_intelligence\n    install_intelligence(app, db, store, support)")
edit(ec/"signatures.py",
    '{"snapshot","commands","claim"}','{"snapshot","commands","claim","intelligence_policy"}')
edit(ec/"routes.py",
    '"config_ack","helper_code","helper_revoke"})',
    '"config_ack","helper_code","helper_revoke","intelligence_policy","intelligence_event","intelligence_consent"})')
edit(ec/"routes.py",
    '            if action=="hello":',
    '''            if action in {"intelligence_policy","intelligence_event","intelligence_consent"}:
                intelligence=app.extensions.get("epicare_intelligence")
                if intelligence is None: return jsonify(error="unavailable"),404
                if action=="intelligence_policy":
                    exact(p,())
                    return jsonify(envelope=signer.sign("intelligence_policy",aud,store.clock(),intelligence.policy(device,customer,aud)))
                if action=="intelligence_consent":
                    exact(p,{"enabled"})
                    intelligence.consent(device,customer,aud,p["enabled"])
                    return jsonify(ok=True)
                return jsonify(intelligence.ingest(device,customer,aud,p))
            if action=="hello":''')
# Existing clients ignore the additive signed snapshot field. New clients can
# avoid calling an unsupported endpoint on a previous server version.
edit(ec/"routes.py",
    '                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot))',
    '                snapshot["intelligence_available"]=app.extensions.get("epicare_intelligence") is not None\n                return jsonify(envelope=signer.sign("snapshot",aud,store.clock(),snapshot))')
edit(ec/"routes.py",
    '                commands=store.pending(device,customer,aud)',
    '                snapshot["intelligence_available"]=app.extensions.get("epicare_intelligence") is not None\n                commands=store.pending(device,customer,aud)')
edit(cc/"shell.py", '("Fernwartung", "/admin/epicare", "tool", False),',
    '("Fernwartung", "/admin/epicare", "tool", False), ("EpiCare Intelligence", "/admin/epicare-intelligence", "tool", False),')
edit(cc/"shell.py", '("Support", "/reseller/support", "support", True),',
    '("Support", "/reseller/support", "support", True), ("EpiCare Intelligence", "/reseller/epicare-intelligence", "tool", False),')
# The production loader uses its packaged cc/templates directory.
for name in ("intelligence.py","intelligence_routes.py"):
    staged[cc/name]=(here/name).read_text()
staged[cc/"templates/cc/intelligence.html"]=(here/"intelligence.html").read_text()
catalog=cc/"translations.tsv"
existing=catalog.read_text()
keys={line.split("\t")[0] for line in existing.splitlines() if line and not line.startswith("#")}
add=[line for line in (here/"translations.tsv").read_text().splitlines() if line.split("\t")[0] not in keys]
staged[catalog]=existing.rstrip()+"\n"+"\n".join(add)+"\n"
for p,s in staged.items():
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(s)
print("Staged",len(staged),"files; no production changes")
