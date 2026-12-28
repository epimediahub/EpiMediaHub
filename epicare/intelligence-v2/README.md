# EpiCare Intelligence / EpiCare 2.0 – Entwicklungsentwurf

**Nicht freigegeben.** Separater Quellcode-Entwurf auf dem Stand des 2.1.3-QA-Zweigs. Keine Änderung der APK-Version, kein Build-Workflow, keine Hetzner-Installation, keine Aktivierung einer Updatekampagne. Die bisherigen EpiCare-Schalter bleiben unverändert.

## Enthalten

- Additiver SQLite-Vorfallverlauf mit getrennten Zuständen erkannt, gestartet, ausgeführt, nachweislich behoben, fehlgeschlagen, offen und wieder verfügbar.
- Signierte, 30 Sekunden gültige gerätegebundene Richtlinie; Standard alle neuen Flags AUS. Bestehende Gerätefreigaben, Server-Schalter und Authentifizierung bleiben erforderlich.
- In-Memory Android-Journal: begrenzte Warteschlange, gleiche Playlist/Medienart, keine Reparatur bei laufender Wiedergabe, 20 Minuten Abkühlzeit, keine Zugangsdaten/Titel/URLs im Protokoll.
- Erste echte Reparatur: erneuter Import der betroffenen Film- oder Serienbibliothek nach lokaler SQLite-Störung; alter persistierter Katalog bleibt erhalten. Erfolg nur bei frischem vollständigem Import mit positiven Zeilen, nicht bei Annahme der Aktion.
- Anbieter-Verdacht nur anhand expliziter 502/503/504-Antworten aller versuchten Katalog-Endpunkte; kein zusätzlicher Netzprobe-Aufruf. Erholung anhand frischer nichtleerer Vollkatalogantwort derselben Medienart. Der Server gleicht den Hash mit verwalteten Playlists des authentifizierten Kunden ab und verlangt zwei unterschiedliche Kunden. Verdacht ist keine bestätigte Ursache.
- Separate Zustimmung für automatische Supportmeldungen; vorhandene Report-Obergrenze, Tickets, Benachrichtigungen und First-Level-Zuweisung über bestehenden SupportStore. Bei Erholung wird nur der automatisch erzeugte Report geschlossen; Kundenmeldungen bleiben bestehen. Die Zuweisung wird beim Abruf neu geprüft. Dashboard: Admin sieht alle aktuellen Zuständigkeiten, Reseller nur eigene; Anbieterkorrelation nur Admin.
- DE/EN/IT/TR/PL: neue App-Zustimmungstexte und Dashboard-Statusübersetzung. EpiGuide-Erweiterung im bestehenden Fernwartungskapitel mit allen fünf Sprachen.
- Andere Reparaturadapter sind bewusst nicht freigeschaltet: EPG, Playlist, Decoder, VPN, Speicher, SmartStream und Konfiguration dürfen nicht ohne spezifischen, geprüften Erfolgsnachweis als automatisch repariert ausgegeben werden. Bestehende SmartStream-/EpiCare-Funktionen arbeiten unabhängig weiter.

## Prüfen / Staging

Die beiden apply_intelligence.py-Skripte sind **nur** für isolierte Arbeitskopien. Die Android-Überlagerung erwartet die bereits angewandten EpiCare-/Internationalisierungs-/2.1.3-Overlays. Der Server erwartet eine isolierte Kopie mit den vorhandenen epicare_service- und control_center-Modulen. Die Skripte ersetzen nur eindeutige Anker, brechen bei Abweichungen ab und installieren nichts. Ein Produktions-Deployment mit Datenbanksicherung, vollständiger Regression, Rollback und Proxy-Prüfung muss separat vorbereitet werden.

```sh
EPICARE_STORE_DIR=server/epicare python -m unittest discover -s epicare/intelligence-v2/tests -v
```

Der Python-Test benutzt die bestehende Store-Klasse und synthetische temporäre SQLite-Datenbanken. Besitzerwechsel werden durch einen Routing-Testdouble simuliert; die produktive Routing-Funktion wird durch das Modul verwendet. Acht Datenbanktests erfolgreich. Quelltext-Staging (Android-Integrationsanker und Server-Overlay) erfolgreich gegen lokale Prüffragmente; Android-Gradle-Kompilierung, Instrumentierung, vollständiger Support-Regressionstest und echtes Fire-TV-Gerät stehen noch aus. Kotlin-Testfälle wurden geschrieben und sind noch nicht ausgeführt. Anbieter-Abgleich gegen eine tatsächliche Playlist-Konfiguration ebenfalls offen.

## EpiGuide-Anleitung

EpiCare erkennt bestimmte technische Fehler automatisch. Wenn eine sichere Reparatur möglich ist, versucht die App diese in einer Nutzungspause im Hintergrund. Erst wenn die Kontrolle erfolgreich ist, gilt der Fehler als behoben. Unter Hilfe > Fernwartung & Einstellungen kannst du die Fehlerüberwachung und die automatische Meldung ungelöster Fehler an deinen zuständigen Support separat erlauben oder beenden. Dabei werden keine Titel oder Zugangsdaten weitergegeben. Deine Supportmeldungen und deren Bearbeitungsstatus findest du wie bisher in EpiCare unter Meine Meldungen. Bei einem Kunden mit Reseller ist zunächst der zuständige Reseller verantwortlich; er kann den Fall zum zentralen Support weiterleiten. Automatische Meldungen sind freiwillig. Die zwei neuen Anweisungstexte sind im bestehenden Fernwartungskapitel integriert; Darstellung und Fokus sind noch im echten Android-Build zu prüfen.
