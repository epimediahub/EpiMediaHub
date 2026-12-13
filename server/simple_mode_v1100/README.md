# Seniorenmodus für EpiMediaHub 1.1.0

Die Gerätekarte im Admin-Dashboard bietet ab Android 1.1.0 drei Einstellungen.

| Einstellung | Verhalten |
| --- | --- |
| Am Gerät wählen | Die App nutzt die lokale Auswahl. Bei neuen Installationen ist der Seniorenmodus aus. |
| Einschalten | Die App übernimmt den Seniorenmodus und zeigt in den Einstellungen die Dashboard-Vorgabe. |
| Ausschalten | Die App nutzt die Standardansicht. Die zuvor am Gerät gewählte Einstellung bleibt gespeichert. |

Die App holt die Vorgabe über den vorhandenen Geräteabgleich. Im Vordergrund läuft der Abgleich ungefähr alle 30 Sekunden, abhängig von der Serverantwort. Beim laufenden Sender bleibt die aktuelle Wiedergabesitzung erhalten. Die neue Oberfläche erscheint beim nächsten Öffnen der Senderliste oder des Hauptmenüs. Die Gerätekarte unterscheidet die gewünschte Einstellung von der bestätigten App-Einstellung. Den Browser nach dem Geräteabgleich aktualisieren. Ältere Clients senden keine Bestätigung.

## Installation

Auf dem Hetzner-Host des Dienstes `epimediahub-provisioning.service` in diesem Verzeichnis ausführen. Für die drei Dateien genügen `install.py`, `simple_mode_v1100.py` und `simple_mode_card.html`. Falls nur das Installationsskript vorliegt, lädt es die beiden fehlenden Dateien und prüft ihre SHA-256-Werte.

```bash
sudo python3 install.py --check
sudo python3 install.py --apply
```

Der zweite Aufruf prüft die Voraussetzungen erneut, legt unter `/var/backups/epimediahub` eine Sicherung an und startet den Provisioning-Dienst kurz neu. Bei einem Fehler stellt er die bisherigen Programmdateien wieder her. Neue Datenbankeinträge zwischen Sicherung und Wiederanlauf bleiben erhalten. Die Änderung ergänzt eine eigene Tabelle, einen Trigger bei Neuzuweisung und die vorhandenen Geräte-Endpunkte. Geräte-IDs, Playlistversionen, VPN und Lizenzbuchungen bleiben unberührt. Es gibt keine automatische Veröffentlichung von APKs.

## Aktualisierung auf Handys

Bei bereits installiertem Seniorenmodus aktualisiert `sudo python3 install.py --card-only` gezielt die Gerätekarte. Der Vorgang prüft vorher den laufenden Dienst und die vorhandene Tabelle. Er sichert nur die bisherige Vorlage, startet den Dienst neu und kontrolliert danach die Route. Bei abweichenden Dashboard-Dateien bricht er ab. Für ältere Installationsskripte bleibt die bisherige Vorlage `simple_mode_v1100.html` verfügbar.

## Prüfung

Für die isolierten Tests wird der vollständige Dashboard-Stand aus dem Zweig `feature/vpn365-admin-quick-action-20261015` benötigt. Die genaue Revision und die Abhängigkeiten stehen im Workflow `simple-mode-dashboard-qa.yml`. Mit `bash check.sh /pfad/zur/kopie/server/epimediahub_provisioning` werden Integration, Rechte, Rückmeldung und Rücknahme mit Testdaten geprüft.
