"""Zuständigkeit für einen Supportfall aus der Provisioning-Datenbank ableiten.

Es werden zwei verschiedene Tatsachen verglichen und nie vermischt:
  * customers.reseller_id          -> wer betreut den Kunden heute
  * lifetime_licenses.reseller_id  -> wer hat die aktive Lizenz verkauft
Nur wenn beides eindeutig denselben aktiven Reseller ergibt, geht der Fall in
dessen First Level. Ohne verkaufte Lifetime-Lizenz zählt stattdessen, ob der
heutige Betreuer das Gerät nachweislich über sein Dashboard aktiviert hat. Jeder andere Fall geht begründet an den Admin.
Dieses Modul liest nur. Es ändert keine Lizenz und bucht keine Credits.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

UNASSIGNED = "__EPIMEDIAHUB_UNASSIGNED__"

REASONS = {
    "seller_and_owner": "Verkauf und Betreuung stimmen überein",
    "admin_confirmed": "Vom Admin bestätigte Betreuung",
    "activated": "Vom Reseller über sein Dashboard aktiviert",
    "direct": "Direktkunde",
    "conflict": "Verkäufer und aktuelle Zuordnung widersprechen sich",
    "origin_unknown": "Jahreslizenz, Aktivierung durch den Reseller nicht belegt",
    "no_licence": "Testgerät, Aktivierung durch den Reseller nicht belegt",
    "reseller_disabled": "Zuständiger Reseller ist gesperrt",
    "inactive": "Kunde oder Gerät ist deaktiviert",
    "unassigned": "Gerät ist keinem Kunden zugeordnet",
    "duplicate": "Gerätekennung ist mehrfach registriert",
    "missing": "Gerät existiert nicht mehr",
}


@dataclass(frozen=True)
class Route:
    reseller: int | None      # None = Admin
    reason: str
    customer: int | None = None
    owner: int | None = None  # aktuelle Kundenzuordnung, nur zur Admin-Klärung
    basis: str = ""           # Fingerabdruck der Entscheidungsgrundlage

    @property
    def confirmable(self):
        """Darf der Admin die Betreuung für den heutigen Besitzer bestätigen?"""
        return self.reseller is None and self.owner is not None and self.reason in {
            "conflict", "origin_unknown", "no_licence"}


def _tables(con):
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def resolve(con, device, confirmed_basis=None, activated_by=lambda device_id, customer: None):
    """confirmed_basis: gespeicherter Fingerabdruck einer Admin-Bestätigung.

    Eine Bestätigung gilt nur, solange Kunde, Besitzer und Lizenzen exakt so
    sind wie zum Zeitpunkt der Bestätigung. Jede Änderung macht sie ungültig.
    """
    row = con.execute(
        """SELECT d.id,d.device_id,d.enabled,d.customer_id,c.name,c.enabled c_enabled,c.reseller_id
           FROM devices d JOIN customers c ON c.id=d.customer_id WHERE d.id=?""", (device,)).fetchone()
    if row is None:
        return Route(None, "missing")
    customer, owner = int(row["customer_id"]), row["reseller_id"]
    owner = int(owner) if owner is not None else None
    if row["name"] == UNASSIGNED:
        return Route(None, "unassigned")
    if not row["enabled"] or not row["c_enabled"]:
        return Route(None, "inactive", customer)
    if con.execute("SELECT COUNT(*) FROM devices WHERE device_id=?", (row["device_id"],)).fetchone()[0] != 1:
        return Route(None, "duplicate", customer)
    tables = _tables(con)
    sellers, licences = set(), []
    if {"lifetime_licenses", "license_subjects"} <= tables:
        for lic in con.execute(
            """SELECT DISTINCT l.id,l.reseller_id,l.customer_id FROM lifetime_licenses l
               JOIN license_subjects s ON s.id=l.subject_id
               WHERE l.status='ACTIVE' AND (s.current_device_id=? OR l.activated_device_id=?) ORDER BY l.id""",
                (row["device_id"], row["device_id"])):
            sellers.add(lic["reseller_id"])
            licences.append(["lifetime", lic["id"], lic["reseller_id"]])
    annual = "annual_device_licenses" in tables and con.execute(
        "SELECT expires_at FROM annual_device_licenses WHERE device_id=? AND revoked_at IS NULL "
        "AND expires_at>strftime('%Y-%m-%dT%H:%M:%SZ','now')",
        (row["device_id"],)).fetchone()
    if annual:
        licences.append(["annual", annual[0], None])
    basis = hashlib.sha256(json.dumps([device, customer, owner, licences]).encode()).hexdigest()

    def admin(reason):
        return Route(None, reason, customer, owner, basis)

    if owner is None:
        return admin("conflict" if any(s is not None for s in sellers) else "direct")
    reseller = con.execute("SELECT enabled FROM resellers WHERE id=?", (owner,)).fetchone()
    if reseller is None or not reseller["enabled"]:
        return admin("reseller_disabled")
    if sellers == {owner}:
        return Route(owner, "seller_and_owner", customer, owner, basis)
    if confirmed_basis and confirmed_basis == basis:
        return Route(owner, "admin_confirmed", customer, owner, basis)
    if sellers:
        return admin("conflict")
    if activated_by(row["device_id"], customer) == owner:      # Test- oder Jahreslizenz
        return Route(owner, "activated", customer, owner, basis)
    return admin("origin_unknown" if annual else "no_licence")
