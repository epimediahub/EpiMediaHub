"""Feste Texte und Codes. Nur Codes werden gespeichert, damit keine Freitexte
mit Zugangsdaten, Titeln oder Adressen in die Supportdaten geraten."""

ISSUES = {
    "picture_stutter": "Bild ruckelt", "no_picture": "Kein Bild", "no_audio": "Kein Ton",
    "av_sync": "Bild und Ton versetzt", "live_unavailable": "Sender geht nicht",
    "epg_wrong": "TV-Programm falsch", "vod_unavailable": "Film oder Serie startet nicht",
    "subtitle": "Untertitel", "vpn": "VPN", "app_error": "App-Fehler", "other": "Anderes Problem",
    "setup": "Einrichtung", "device_swap": "Gerätetausch",
    "wrong_language": "Falsche Sprache", "wrong_metadata": "Falsches Poster oder Beschreibung", "scene_wrong": "Intro- oder Abspannerkennung fehlerhaft",
}
STATUS = {
    "new": "Neu", "accepted": "Übernommen", "working": "In Bearbeitung",
    "waiting_customer": "Wartet auf Kunde", "waiting_fix": "Wartet auf Anbieter oder Fix",
    "escalated": "Eskaliert", "resolved": "Gelöst", "reopened": "Wieder geöffnet",
}
STATUS_TONE = {"new": "info", "reopened": "warn", "escalated": "warn", "waiting_customer": "idle",
               "waiting_fix": "idle", "resolved": "ok"}
CUSTOMER_TEXT = {"received":"Eingegangen","forwarded":"Weitergeleitet","working": "Wir kümmern uns", "question": "Bitte kurz antworten", "resolved": "Gelöst"}
SOLUTIONS = {
    "network": "Internet oder WLAN beim Kunden behoben", "app_restart": "App oder Gerät neu gestartet",
    "alternative": "Anderen Stream im Senderbanner gewählt", "maintenance": "App-Wartung hat geholfen",
    "update": "App aktualisiert", "setup_done": "Einrichtung abgeschlossen",
    "provider": "Störung beim Anbieter ist beendet", "platform_fix": "Fehler in App oder Server behoben",
    "no_repro": "Problem tritt nicht mehr auf", "explained": "Bedienung erklärt",
}
INTERNAL_SOLUTIONS = {"device_moved": "Gerät hat den Kunden gewechselt", "device_removed": "Gerät wurde entfernt",
                      "incident": "Mit dem Vorfall gelöst"}
ESCALATION_REASONS = {
    "app_bug": "Fehler in der App, wiederholbar", "after_update": "Seit einer neuen Version",
    "server": "Server, Kopplung oder Lizenzprüfung", "several": "Mehrere Kunden gleichzeitig betroffen",
    "no_solution": "Alle bekannten Schritte ohne Erfolg", "no_rights": "Mir fehlt eine Berechtigung",
    "ownership": "Zuständigkeit unklar", "security": "Sicherheitsverdacht",
}
WISHES = {"analyse": "Ursache prüfen", "fix": "Fehler beheben", "action": "Aktion ausführen, die ich nicht darf",
          "decide": "Entscheidung treffen"}
REPEATABLE = {"yes": "Ja", "no": "Nein", "unknown": "Unbekannt"}
RETURN_REASONS = {"known_solution": "Bekannte Lösung genügt", "need_info": "Angaben fehlen",
                  "customer_side": "Ursache liegt beim Kunden", "fixed": "Behoben, bitte beim Kunden prüfen"}
QUESTIONS = {
    "one_channel": "Betrifft es nur diesen Sender?", "still": "Besteht das Problem noch?", "all_channels": "Sind alle Sender betroffen?",
    "other_apps": "Funktionieren andere Apps mit Internet?", "restarted": "Hast du das Gerät schon neu gestartet?",
    "since_update": "Trat es nach einem Update auf?", "other_title": "Startet ein anderer Film?",
    "vpn_off": "Geht es ohne VPN?", "loud": "Ist der Ton am Fernseher eingeschaltet?",
}
ANSWERS = {"yes": "Ja", "no": "Nein", "unknown": "Weiß nicht"}
COMMANDS = {
    "diagnose": ("Diagnose abrufen", "Liest nur technische Werte, ändert nichts."),
    "refresh_playlist": ("Playlist-Daten neu laden", "Lädt beim nächsten Öffnen neu. Zugangsdaten bleiben gleich."),
    "refresh_epg": ("TV-Programm neu laden", "Erneuert nur den Programm-Zwischenspeicher."),
    "refresh_vod": ("Videothek neu laden", "Wird vorgemerkt und beim nächsten Öffnen ausgeführt."),
    "clear_owned_cache": ("App-Zwischenspeicher erneuern", "Favoriten, Lizenz und Einstellungen bleiben."),
    "restore_good": ("Letzten guten Zustand herstellen", "Setzt App-Einstellungen zurück. Nur Admin."),
    "set_player_profile": ("Playerprofil ändern", "Wirkt ab der nächsten Wiedergabe. Nur Admin."),
}
DEFAULT_ACTIONS = ("diagnose",)      # gilt für jeden Reseller, solange der Admin nichts anderes festlegt
DELEGABLE = ("diagnose", "refresh_playlist", "refresh_epg", "refresh_vod", "clear_owned_cache")
COMMAND_STATUS = {"queued": "Wartet auf das Gerät", "claimed": "Vom Gerät übernommen", "success": "Ausgeführt",
                  "failed": "Fehlgeschlagen", "expired": "Abgelaufen", "cancelled": "Abgebrochen"}
FLAGS = {
    "support": ("Fehlermeldungen", "Kunden können Probleme in der App melden."),
    "remote": ("Fernwartung", "Aus bricht alle offenen Wartungsaufträge ab."),
    "self_heal": ("Selbsthilfe", "Begrenzte Reparatur direkt in der App."),
    "monitor": ("Freiwilliges Monitoring", "Nur bei Kunden mit Einwilligung."),
    "manual_stream": ("Stream wechseln im Senderbanner", "Kein Knopf im laufenden Bild."),
    "recovery": ("Wiederherstellung", "Letzter guter Zustand nach Problemen."),
    "setup": ("Einrichtungshilfe", "Geführte Einrichtung in der App."),
    "trusted_helper": ("Vertrauensperson", "Einmaliger Hilfecode, 15 Minuten gültig."),
    "staged_updates": ("Gestaffelte Updates", "Schalter vorhanden, gestaffelte Auslieferung noch nicht nachgewiesen."),
}
PLATFORMS = {"fire_tv": "Fire TV", "android_tv": "Android TV", "android_mobile": "Android Handy/Tablet", "other": "Andere"}
NETWORK = {"unknown": "Unbekannt", "offline": "Offline", "wifi": "WLAN", "ethernet": "Kabel", "mobile": "Mobilfunk"}
ERRORS = {"none": "Keiner", "offline": "Kein Internet", "dns": "Serveradresse nicht auflösbar", "timeout": "Zeitüberschreitung",
          "http_auth": "Zugang abgelehnt", "http_forbidden": "Zugriff gesperrt", "http_unavailable": "Quelle nicht verfügbar",
          "decoder": "Videodecoder", "buffering": "Nachladen", "storage": "Speicher", "unknown": "Unbekannt"}
DIAG = {"platform": "Plattform", "version": "App-Version", "build": "Build", "free_mb": "Freier Speicher",
        "network": "Netzwerk", "error": "Letzter Fehler", "vpn": "VPN aktiv", "smart_stream": "SmartStream",
        "playback": "Wiedergabe lief", "attempts": "Reparaturversuche"}

_BASE = ["Frage, ob andere Apps auf dem Gerät Internet haben.", "Lass die App vollständig schließen und neu öffnen."]
GUIDES = {
    "picture_stutter": (["Im Senderbanner „Stream wechseln“ wählen, falls angeboten.", "Prüfen, ob es nur ein Sender ist.",
                         "Bei WLAN: Gerät näher an den Router stellen oder Kabel nutzen."], ["diagnose"], ["all_channels", "vpn_off"]),
    "no_picture": (["Anderen Sender testen.", "Im Senderbanner „Stream wechseln“ wählen.", *_BASE], ["diagnose"], ["all_channels", "other_apps"]),
    "no_audio": (["Lautstärke und Stummschaltung am Fernseher prüfen.", "In der Wiedergabe-Info eine andere Tonspur wählen."],
                 ["diagnose"], ["loud", "all_channels"]),
    "av_sync": (["Sender kurz wechseln und zurückkehren.", "Tonverzögerung in den Fernseher-Einstellungen prüfen."], ["diagnose"], ["all_channels"]),
    "live_unavailable": (["Im Senderbanner „Stream wechseln“ wählen.", "Prüfen, ob weitere Kunden denselben Fehler melden.", *_BASE],
                         ["diagnose", "refresh_playlist"], ["all_channels", "other_apps"]),
    "epg_wrong": (["Uhrzeit und Zeitzone am Gerät prüfen.", "TV-Programm neu laden lassen."], ["refresh_epg"], ["all_channels"]),
    "vod_unavailable": (["Einen anderen Titel testen.", "Videothek neu laden lassen."], ["refresh_vod", "diagnose"], ["other_title", "other_apps"]),
    "subtitle": (["In der Wiedergabe-Info die Untertitelspur prüfen.", "Anderen Titel testen."], ["diagnose"], ["other_title"]),
    "wrong_language": (["In der Wiedergabe-Info verfügbare Tonspuren prüfen.", "Erwartete und tatsächliche Sprache vergleichen."], ["diagnose"], ["other_title","still"]),
    "wrong_metadata": (["Prüfen, ob Titel und Beschreibung zum Inhalt passen."], ["refresh_vod"], ["still"]),
    "scene_wrong": (["Staffel, Folge und Fehlerbild prüfen."], ["diagnose"], ["still"]),
    "vpn": (["VPN in der App aus- und wieder einschalten.", "Laufzeit unter VPN prüfen."], ["diagnose"], ["vpn_off", "other_apps"]),
    "app_error": ([*_BASE, "Prüfen, ob ein App-Update verfügbar ist."], ["diagnose", "clear_owned_cache"], ["restarted", "since_update"]),
    "setup": (["Kopplungscode in der App öffnen.", "Code hier unter „Gerät verbinden“ eingeben."], [], ["other_apps"]),
    "device_swap": (["Neues Gerät koppeln und die App einmal starten.", "Danach die Lizenz unter „Lizenzen“ übertragen. Der Fall überträgt nichts automatisch."],
                    [], ["still"]),
    "other": (_BASE, ["diagnose"], ["still", "restarted"]),
}
HISTORY = {
    "created": "Meldung eingegangen", "repeat": "Gleiche Meldung erneut gesendet", "routed": "Zuständigkeit geändert",
    "accept": "Übernommen", "work": "Bearbeitung begonnen", "ask": "Rückfrage gesendet", "answer": "Kunde hat geantwortet",
    "escalate": "An den Admin eskaliert", "take": "Vom Admin übernommen", "return": "An den Reseller zurückgegeben",
    "wait_fix": "Wartet auf Anbieter oder Fix", "resolve": "Gelöst", "reopen": "Wieder geöffnet",
    "command": "Wartungsauftrag angelegt", "cancelled": "Wartungsaufträge abgebrochen", "note": "Notiz",
    "confirm": "Zuständigkeit bestätigt", "priority": "Priorität geändert", "update": "App-Update empfohlen",
}

SCOPES={"single":"Nur dieser Inhalt","multiple":"Mehrere Inhalte","all":"Alle Inhalte","unknown":"Weiß nicht","season":"Ganze Staffel","series":"Ganze Serie"}
MEDIA_KINDS={"live":"Sender","movie":"Film","series":"Serie","episode":"Folge"}
LANGUAGES={"de":"Deutsch","en":"Englisch","it":"Italienisch","tr":"Türkisch","pl":"Polnisch","es":"Spanisch","fr":"Französisch","pt":"Portugiesisch","ar":"Arabisch","ru":"Russisch","sq":"Albanisch","hr":"Kroatisch","sr":"Serbisch","el":"Griechisch","nl":"Niederländisch","other":"Andere Sprache","unknown":"Weiß nicht"}
