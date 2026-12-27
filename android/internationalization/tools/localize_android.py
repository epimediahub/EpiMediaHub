"""Conservative migration: translate exact reviewed UI literals, never stream data."""
from pathlib import Path
import re, json, sys
root=Path(sys.argv[1])
catalog=root/'app/src/main/assets/epi_ui_translations.tsv'
keys={row.split('\t')[0] for row in catalog.read_text().splitlines() if not row.startswith('#')}
ui=root/'app/src/main/java/de/epimediahub/app/ui'
pattern=re.compile(r'\b(Text|DemoText|FocusCard|EpiTopBar|V2000DialogTitle|V2000DialogBody|V2000DialogAction|EmptyState|DemoCard|HomeTile|V1103HomeTile|V083Tile)\((\s*)("(?:[^"\\\n]|\\.)*")')
def literal(m):
    try: value=json.loads(m[3])
    except ValueError:return m[0]
    if value not in keys or '$' in value:return m[0]
    return f'{m[1]}({m[2]}epiText({m[3]})'
for p in ui.glob('*.kt'):
    s=p.read_text()
    n=pattern.sub(literal,s)
    if p.name in ('V083Home.kt','V1100SimpleUi.kt'):
        def two(m):
            try: value=json.loads(m[2])
            except ValueError:return m[0]
            return m[1]+('epiText('+m[2]+')' if value in keys else m[2])
        n=re.sub(r'(\b(?:V083Tile|V1103HomeTile)\(\s*(?:epiText\()?"[^"\n]*"\)?\s*,\s*)("(?:[^"\\\n]|\\.)*")',two,n)
    if p.name=='V2006VisualGuide.kt':
        n=n.replace('Text(value,color=color','Text(epiText(value),color=color').replace('Text(label,color=Color.White','Text(epiText(label),color=Color.White').replace('if(phase==lesson.phases-1)"Beispiel zurücksetzen"','if(phase==lesson.phases-1)epiText("Beispiel zurücksetzen")')
    if n!=s:p.write_text(n)
