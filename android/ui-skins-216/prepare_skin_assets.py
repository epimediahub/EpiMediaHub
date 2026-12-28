#!/usr/bin/env python3
"""Separate public in-app design assets from the existing private artwork.
Debug resource overlay is test-only; the pack is created only on an authorized local host."""
from pathlib import Path
import argparse, json, shutil, zipfile, re
p=argparse.ArgumentParser()
p.add_argument('project',type=Path);p.add_argument('--pack',type=Path)
opts=p.parse_args()
main=opts.project/'app/src/main'; debug=opts.project/'app/src/debug'
raw=main/'res/raw/theme_catalog.json'; assets=main/'assets'
original=json.loads(raw.read_text())
assert len(original['themes'])>400 and all(not k in original['themes'] for k in ('midnight','royal_gold'))
standard=[('epi_blue','Epi Blue','#61B7FA'),('midnight','Midnight','#C3CCD8'),('aurora','Aurora','#D8B3FF'),('royal_gold','Royal Gold','#F1CA79'),('epi_glass','Epi Glass','#86E4E7'),('epi_light','Epi Light','#BDE7FC')]
public={'groups':[{'id':'standard','label':'EpiMediaHub','themes':[k for k,_,_ in standard]}],
        'themes':{'default':{'label':'Epi Blue','group':'standard','accent':'#61B7FA','family':False}}}
for key,label,accent in standard:public['themes'][key]={'label':label,'group':'standard','accent':accent,'family':False}
private={'groups':[],'themes':{k:v for k,v in original['themes'].items() if v.get('family')}}
for group in original['groups']:
    ids=[k for k in group['themes'] if k in private['themes']]
    if ids:private['groups'].append(dict(group,themes=ids))
assert len(private['themes'])==413
variants=json.loads((assets/'skin_variants_v131.json').read_text())
assert len(variants['teams'])==134
pictures={p['asset'] for t in variants['teams'] for v in t['variants'] for p in v.get('portraits',[])}
pictures.update(v['pairAsset'] for t in variants['teams'] for v in t['variants'] if v.get('pairAsset'))
assert all((assets/name).is_file() and re.fullmatch(r'(skin_portraits|skin_portraits_v132)/[A-Za-z0-9_-]+\.(png|webp|jpg|jpeg)',name) for name in pictures)
marks=[f for f in (main/'res/drawable-nodpi').iterdir() if f.name.startswith(('official_','historical_','theme_'))]
assert len(marks)>130
# Do not upload the ZIP to the public repository or a public Actions artifact.
if opts.pack:
    opts.pack.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(opts.pack,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('theme_catalog.json',json.dumps(private,ensure_ascii=False))
        z.write(assets/'skin_variants_v131.json','skin_variants_v131.json')
        for name in sorted(pictures):z.write(assets/name,name)
        for f in marks:
            if f.name.startswith(('official_','historical_')):z.write(f,'marks/'+f.name)
        for name in ('skin_artwork_v132_sources.json','skin_portraits_v131_sources.json'):
            z.write(assets/'licenses'/name,'licenses/'+name)
    opts.pack.chmod(0o600)
# Debug-only resources retain all preexisting regression fixtures.
full={'groups':public['groups']+private['groups'],'themes':dict(private['themes'],**public['themes'])}
(debug/'res/raw').mkdir(parents=True,exist_ok=True)
(debug/'res/raw/theme_catalog.json').write_text(json.dumps(full,ensure_ascii=False))
(debug/'res/drawable-nodpi').mkdir(parents=True,exist_ok=True)
for f in marks:shutil.move(f,debug/'res/drawable-nodpi'/f.name)
(debug/'assets').mkdir(parents=True,exist_ok=True)
for name in ['skin_variants_v131.json','skin_portraits','skin_portraits_v132']:
    shutil.move(assets/name,debug/'assets'/name)
(debug/'assets/licenses').mkdir(parents=True,exist_ok=True)
for name in ('skin_artwork_v132_sources.json','skin_portraits_v131_sources.json'):
    shutil.move(assets/'licenses'/name,debug/'assets/licenses'/name)
raw.write_text(json.dumps(public,ensure_ascii=False));(assets/'theme_catalog.json').write_text(json.dumps(public,ensure_ascii=False))
keep=main/'res/raw/keep.xml'
if keep.exists():
    shutil.move(keep,debug/'res/raw/keep.xml')
assert not list((main/'res/drawable-nodpi').glob('official_*'))
assert not any(f.name.startswith('skin_portraits') for f in assets.iterdir())
print('PASS: six public designs; 413 private definitions and all private marks/portraits removed from release source set.')
