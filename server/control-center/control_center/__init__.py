"""EpiMediaHub Control Center: Redesign und Zwei-Ebenen-Support als additives Modul.

Aufruf als letzte Zeile der wsgi.py, nach install_epicare(app, db).
Abschalten ohne Deployment: EPIMEDIAHUB_CONTROL_CENTER=0 setzen und den Dienst neu starten.
"""
from __future__ import annotations

import os
from pathlib import Path


def install(app, db):
    if os.environ.get("EPIMEDIAHUB_CONTROL_CENTER", "1") == "0" or app.extensions.get("control_center"):
        return
    for name in ("epimediahub_dashboard_v080", "epimediahub_dashboard_security", "epicare_support", "epimediahub_update_control"):
        if not app.extensions.get(name):
            raise RuntimeError(f"Control Center benötigt zuerst: {name}")
    import app as core
    from epicare_service.store import Store, validate_command
    from update_control import authenticate, campaign

    from .pages import install_pages
    from .shell import install_session_guard, install_shell, install_templates
    from .support_routes import install_support
    from .support_store import SupportStore

    directory = Path(os.environ.get("EPIMEDIAHUB_DATA_DIR", "/var/lib/epimediahub")) / "epicare"
    store = Store(directory / "epicare.db")
    # Only 2.1.1 and later can display and answer the structured questions.
    # An explicit zero remains the operator's emergency opt-out.
    support = SupportStore(store, db, validate_command, int(os.environ.get("EPIMEDIAHUB_SUPPORT_QUESTION_BUILD", "2101") or 0))
    app.extensions["control_center"] = support
    install_templates(app)
    install_session_guard(app, db, lambda: core.ADMIN_PASSWORD)
    install_shell(app, db, support)
    from .i18n import install_locale
    install_locale(app)
    install_pages(app, db, store, support)
    install_support(app, db, support, authenticate, campaign)
    from epicare_service.signatures import EnvelopeSigner
    from .messages import install_messages
    install_messages(app, db, store, support, authenticate, EnvelopeSigner.load(directory / "signer.pem"))

    from .domain_switch import install_domain_switch
    install_domain_switch(app, db)
