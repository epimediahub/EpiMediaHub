"""Wrap reviewed whole static labels in translation calls. Never translate user data or form values."""
import re
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent.parent/'control_center'
KEYS={s.split('\t',1)[0] for s in (ROOT/'translations.tsv').read_text().splitlines() if s and not s.startswith('#')}
TAG=re.compile(r'({{.*?}}|{%.*?%}|{#.*?#}|<[^>]+>)',re.S)
ATTR=re.compile(r'\b(aria-label|placeholder|data-confirm|title|label)="([^"{}]+)"')
def wrap(t):
    if t.strip() not in KEYS:return t
    key=t.strip();return t[:len(t)-len(t.lstrip())]+'{{ _('+json.dumps(key,ensure_ascii=False)+') }}'+t[len(t.rstrip()):]
for f in (ROOT/'templates').rglob('*.html'):
    s=f.read_text()
    tokens=TAG.split(s)
    inside=False
    for i,t in enumerate(tokens):
        if i%2==0:
            if not inside:tokens[i]=wrap(t)
        elif t.startswith('<'):
            if re.match(r'<(?:script|style)\b',t,re.I):inside=True
            elif re.match(r'</(?:script|style)\b',t,re.I):inside=False
            if not inside:tokens[i]=ATTR.sub(lambda m:m[1]+'="{{ _(\''+m[2].replace("'", "\\'")+'\') }}"' if m[2] in KEYS else m[0],t)
        elif t.startswith('{{') and not inside and '_(' not in t:
            # Only exact, reviewed constant strings inside output expressions.
            tokens[i]=re.sub(r"(?<![\w.])'([^'\n]+)'",lambda m:"_('"+m[1]+"')" if m[1] in KEYS else m[0],t)
    f.write_text(''.join(tokens))
