# EpiMediaHub Control Center — Server-Deployment
Additive Admin/Reseller UI and EpiCare L1/L2 workflow. Installs against current
/opt/epimediahub/provisioning, not a copied production snapshot.

Run the self-contained deploy_control_center.py using the provisioning virtualenv
as root. By default it checks the exact live source and synthetic isolated tests.
--apply additionally makes verified online SQLite backups, copies only the reviewed
overlay, restarts provisioning once, and checks routes. A failed post-check restores
the old source files. --rollback /root/epimediahub-control-center-backups/cc-...
withdraws outstanding delegated actions and restores the previous dashboard; it
does not overwrite active databases with old snapshots.

The current logo is retained. The bundled fallback is the exact original
390x130 app brand_header.png (verified SHA256 e9b05e0d37f6...). No live data, private
key, environment file or old provisioning source is shipped.

No new APK, required/optional update campaign, or EpiCare feature flag is activated.
Technical operations remain behind existing device consent and EpiCare protection.
After deployment, all dashboard users should log in again. Real EpiScene/VPN service
checks and Fire TV/phone smoke tests are still required. App-side Yes/No answers,
mail/background push, MFA and staged-update automation are not part of this release.

## Zentrale Domain-Umstellung
Admin → Mehr → Domainwechsel. Exakten bisherigen und neuen Host eingeben,
Vorschau prüfen, ausdrücklich bestätigen. Alle aktuell verwalteten M3U-, Xtream-
und EPG-Adressen der betroffenen Kunden (auch Reseller) werden atomar umgestellt.
Ports, Protokoll, Benutzername, Passwort, Pfade, Query und Playlist-IDs bleiben
erhalten. Aktivierte Geräte erhalten eine neue Konfigurationsversion über die
bereits vorhandene authentifizierte Sync-API. Offline-Geräte synchronisieren
beim nächsten Kontakt. Lokale Privat-Playlists, alte Backups, Analyse-Accounts
und Cache-Daten werden nicht verändert. Aktive Wiedergabe kann eine erneute
Verbindung erfordern. Neue Provider-Domain vor Bestätigung prüfen; keine
automatischen Anbieter-Loginversuche. Rücknahme im Verlauf, solange die
betroffenen Konfigurationen seit dem Wechsel nicht anderweitig verändert wurden.

## Kommunikation
Private Admin-/Reseller-Gespräche, Empfänger-Vorschau, Kundenmitteilungen mit
Ablauf/Zurückziehen und bestätigtem Empfang. Admin darf alle berechtigten
Geräte auswählen, Reseller nur zweifelsfrei eigene. Sofortige Unterbrechung nur
für Admin. Versand an Geräte setzt einen kompatiblen App-Build >=2101 voraus;
2.1.0 erhält keine Mitteilungen. Die App-Anzeige ist ein separater Build,
nicht Bestandteil dieses Serverinstallers. Browser-Hinweise funktionieren
bei geöffnetem Dashboard; kein Hintergrund-Push oder SMTP-Versand.

Installation preserves a differing live `dashboard_diagnostics.html` without
replacement, after authenticated rendering and access-control tests against the
actual live source. Other differing templates still require manual review.
