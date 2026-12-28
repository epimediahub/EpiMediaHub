# EpiCare Intelligence / 2.1.4 – isolierter QA-Kandidat

**Keine Veröffentlichung oder Hetzner-Installation.** Die Workflow-Datei baut nur einen QA-Kandidaten für den bestehenden offiziellen App-Namen und Signaturschlüssel. Alle neuen serverseitigen Schalter sind standardmäßig AUS. Das Live-Dashboard und laufende Updatekampagnen bleiben unverändert.

## Funktionsumfang und Grenzen

- EpiCare-Journal: erkannt, gestartet, ausgeführt (Prüfung offen), nachweislich behoben, fehlgeschlagen, offen und wieder verfügbar. Nur eine frische, zum betroffenen Profil und Komponentenschlüssel passende Beobachtung darf einen Reparaturversuch bestätigen.
- Signierte 30-Sekunden-Geräterichtlinie mit bestehenden Monitor-/Self-Heal-Schaltern, separater Zustimmung für automatische Supportmeldungen und Abbruch bei widerrufener Freigabe. Keine Übertragung von Playlist-IDs, Zugangsdaten, Titeln, URLs oder freien Logs.
- VOD: scoped Neuimport lokaler Katalogstörungen in einer Nutzungspause; alter persistierter Katalog bleibt. EPG: erneuter Abruf für konkret betroffene Sender mit EPG-ID und wiederholtem Fehlschlag; vorhandene gültige Anzeige bleibt erhalten. Playlist/Netz: neuer Metadatenabruf nur im gewählten Profil und ohne neue Wiedergabe. Authentifizierungsfehler/Anbieterfehler lösen keine lokale Netzwerkreparatur aus.
- Speicher: temporäre RAM-Caches nur bei gemeldetem Android-Speicherdruck freigeben, danach Druck erneut messen. VPN: nur zuvor verifizierte, ausgewählte VPN-Verbindung wiederherstellen, unter gültiger Richtlinie und ohne Wechsel auf direkte Verbindung. Kein Betriebssystem-weites Zurücksetzen.
- SmartStream und Kompatibilitätsplayer: vorhandene, bereits autorisierte Wiederherstellung beobachten (kein zweiter Player); Exo-SmartStream bzw. VLC mit laufendem Videoausgang und Zeitfortschritt erst nach 30 Sekunden bestätigen. Konfiguration: bei Decoderfehler und belegter Änderung eines zuvor stabilen Remote-Player-Profils im Leerlauf zurücksetzen; Erfolg erst bei stabiler Wiedergabe im selben Stationskontext. Die Adapter decken nicht jeden möglichen Android-, Decoder-, VOD- oder VPN-Fehler ab.
- Die EPG-/Poster-/Live-TV-Vorschau aus 2.1.3 bleiben erhalten. D-Pad-Links auf VOD-Postern folgt explizit der vorherigen Karte; erst links am Reihenanfang erfolgt Rückkehr zur aktiven Kategorie.
- Provider-Verdacht nur bei expliziten 502/503/504-Antworten aller versuchten Katalog-Endpunkte und mindestens zwei unterschiedlichen Kunden mit autorisierten Playlists. Kein zusätzlicher Prüfstream und keine behauptete bestätigte Ursache.
- Separate Zustimmung für automatische Meldungen; Routing über bestehendes Reseller-First-Level-/Admin-Supportsystem. Bei Erholung wird nur eine automatisch erstellte Meldung geschlossen, nie ein unabhängiges Kundenticket. Aktualisierte DE/EN/IT/TR/PL-Texte und EpiGuide-Kapitel.
- Erneuter Routerwechsel, VPN-Profilimport oder Änderung einer Playlist durch den Kunden bleiben weiterhin normale Benutzeraktionen. EpiCare ändert keine Berechtigungen oder Zugangsdaten.

## Prüfpfad

Python-Datenbanktests mit tatsächlichem Store und temporären SQLite-Datenbanken:
```sh
EPICARE_STORE_DIR=server/epicare python -m unittest discover -s epicare/intelligence-v2/tests -v
```
Die Python-Tests prüfen die Zustandsübergänge und Rechte mit simuliertem Geräte-/Reseller-Routing. Beide Server- und Android-Overlay-Skripte verwenden eindeutige Anker, um unpassende Quellstände nicht zu überschreiben. Lokale fragmentbasierte Integrationsprüfung erfolgreich; die tatsächliche vollständige Gradle-Kompilierung, Tests und signierte APK-Validierung laufen ausschließlich im QA-Workflow. Das reale Fire-TV-Verhalten und die Installation gegen den aktuellen Hetzner-Stand müssen danach separat überprüft werden.

Keine Produktionseinschaltung, bevor Serverinstallation mit konsistentem Backup, Regressionstest, Rollback und öffentlichen Schnittstellenprüfungen erfolgreich ist. 
