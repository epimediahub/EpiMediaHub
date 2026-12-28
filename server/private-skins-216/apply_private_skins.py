#!/usr/bin/env python3
"""Stage private-skin handlers and administrator-only control on the current dashboard source."""
from pathlib import Path
import shutil, sys
root=Path(sys.argv[1])
init=root/'__init__.py'
template=root/'templates/cc/device.html'
src=Path(__file__).with_name('private_skins.py')
code=init.read_text()
anchor='    install_domain_switch(app, db)'
assert code.count(anchor)==1, 'Unexpected control center install anchor'
markup=template.read_text()
point="{% if role=='admin' and not device.unassigned %}"
assert markup.count(point)==1, 'Unexpected device template anchor'
panel="""
{% if role=='admin' and android and private_skin_state is defined %}
<section class="panel" aria-labelledby="h-private-skins"><h2 id="h-private-skins">Private Skins</h2>
<p>{{ 'Freigegeben' if private_skin_state(device.id) else 'Nicht freigegeben' }}</p>
<form method="post" action="/admin/devices/{{ device.id }}/private-skins">
<input type="hidden" name="csrf" value="{{ private_skin_csrf }}">
<input type="hidden" name="grant" value="{{ '0' if private_skin_state(device.id) else '1' }}">
<button type="submit">{{ 'Freigabe entziehen' if private_skin_state(device.id) else 'Private Skins freigeben' }}</button>
</form></section>
{% endif %}
"""
shutil.copyfile(src,root/'private_skins.py')
init.write_text(code.replace(anchor,anchor+'\n    from .private_skins import install_private_skins\n    install_private_skins(app, db)',1))
template.write_text(markup.replace(point,point+panel,1))
print('Private skins controls staged.')
