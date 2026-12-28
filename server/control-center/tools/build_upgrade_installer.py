#!/usr/bin/env python3
"""Build a self-contained, checksum-pinned QA installer from reviewed source."""
import ast,base64,hashlib,io,zipfile
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
old=(BASE/"deploy_control_center.py").read_text()
tree=ast.parse(old)
names={"require","sha","prop","service_info","NoRedirect","request","healthy","wait_health","verify_routes","load","source_copy","same_source","mode_tree","test_live","readonly","preflight_schema","backup_db","atomic","metadata"}
constants={"ROOT","SERVICE","BACKUPS","PYTHON","LOCAL","PUBLIC","ASSETS","MiB","GiB"}
parts=[]
for n in tree.body:
    if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in constants for t in n.targets):
        parts.append(ast.get_source_segment(old,n))
    if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:
        text=ast.get_source_segment(old,n)
        if n.name=="test_live":text=text.replace('"test_messages","-q"','"test_messages","test_context","-q"')
        parts.append(text)
buffer=io.BytesIO()
with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for folder in ("control_center","tests","tools","assets"):
        for p in (BASE/folder).rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts or p.name.endswith(".pyc") or p.name=="build_upgrade_installer.py":continue
            entry=zipfile.ZipInfo(str(p.relative_to(BASE)),date_time=(2026,12,27,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(entry,p.read_bytes())
payload=buffer.getvalue()
out=Path(sys.argv[1])
out.write_text("#!/usr/bin/env python3\n"+"\n\n".join(parts)+"\n\nPAYLOAD_SHA="+repr(hashlib.sha256(payload).hexdigest())+"\nPAYLOAD="+repr(base64.b64encode(payload).decode())+"\n\n"+(HERE/"upgrade_runtime.py").read_text())
print("Built",out.name,"SHA-256",hashlib.sha256(out.read_bytes()).hexdigest())
