#!/usr/bin/env python3
"""Haengt die Kunden-Skins hinter die privaten Skins ins Control Center. Aendert private_skins.py nicht.

    python3 apply_custom_skins.py /pfad/zu/control_center
"""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
init = root / '__init__.py'
code = init.read_text()
anchor = '    install_private_skins(app, db)'
assert code.count(anchor) == 1, 'Anker nicht gefunden: zuerst private-skins-216 anwenden'
assert 'custom_skins' not in code, 'Kunden-Skins sind schon eingebaut'
shutil.copyfile(Path(__file__).with_name('custom_skins.py'), root / 'custom_skins.py')
init.write_text(code.replace(anchor, anchor + '\n    from .custom_skins import install_custom_skins\n    install_custom_skins(app, db)', 1))
print('Kunden-Skins eingebaut, Schalter EPIMEDIAHUB_CUSTOM_SKINS steht auf aus.')
