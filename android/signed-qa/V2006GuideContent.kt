package de.epimediahub.app.ui

/** Every chapter uses an isolated, deterministic demo; no account or player calls. */
internal enum class V2006GuideId {
    REMOTE, LIVE, EPG, STREAM, SPORT, DEMAND, VOD, SCENE, COLLECTIONS, PLAYLIST, SENIOR, SETTINGS
}
internal data class V2006GuideLesson(
    val id:V2006GuideId, val title:String, val description:String,
    val steps:List<String>, val practice:String, val phases:Int
)
internal object V2006GuideContent {
    val lessons=listOf(
        V2006GuideLesson(V2006GuideId.REMOTE,"So bedienen Sie EpiMediaHub","Die Fernbedienung genügt. Die helle Umrandung zeigt Ihre Auswahl.",listOf(
            "Mit den Pfeiltasten eine Kachel auswählen.","OK öffnet den gewählten Bereich. Zurück führt zur vorherigen Ansicht."),"Auswahl bewegen",3),
        V2006GuideLesson(V2006GuideId.LIVE,"Live-TV und Senderwechsel","Wählen Sie unter Live-TV eine Kategorie und einen Sender.",listOf(
            "Während Live-TV: Hoch / Runter oder Links / Rechts wechselt den Sender.","OK öffnet die Kanalliste. Menü / Info öffnet die Wiedergabeinformationen."),"Sender wechseln",3),
        V2006GuideLesson(V2006GuideId.EPG,"EpiSmart EPG","Erkennen Sie auf einen Blick, was gerade läuft und was danach kommt.",listOf(
            "In der Senderliste oder über EPG sehen Sie die Programminformationen.","Externe geprüfte Daten haben Vorrang. Unbestätigte Daten lösen keinen sicheren On-Demand-Vorschlag aus."),"Programmbeginn simulieren",2),
        V2006GuideLesson(V2006GuideId.STREAM,"EpiSmartStream","Mehrere Qualitätsvarianten können zu einem Sender gehören.",listOf(
            "Einstellungen → EpiMediaHub Smart-Funktionen → EpiSmartStream aktivieren.","Bei Wiedergabeproblemen kann die App eine Alternative desselben Senders versuchen. Falsch beschriftete Anbieterstreams sind nicht automatisch erkennbar."),"Störung simulieren",2),
        V2006GuideLesson(V2006GuideId.SPORT,"Smart Sport","Geeignete 50-FPS-Streams können Bewegungen flüssiger darstellen.",listOf(
            "Smart Sport in den Smart-Funktionen einschalten.","Bei einem geeigneten Vorschlag entscheiden Sie selbst, ob Sie den Sportmodus starten möchten."),"Sportmodus ausprobieren",2),
        V2006GuideLesson(V2006GuideId.DEMAND,"Smart On Demand","Eine laufende Sendung von Anfang an sehen, wenn sie passend verfügbar ist.",listOf(
            "Smart On Demand in den Smart-Funktionen aktivieren.","Beim Vorschlag „Von Anfang an ansehen“ wählen oder mit „Weiter Live-TV“ ablehnen. Kein Treffer bedeutet: keine passende bestätigte Verfügbarkeit."),"Von Anfang an ansehen",2),
        V2006GuideLesson(V2006GuideId.VOD,"Filme, Serien und Mediatheken","Suchen Sie einen Titel oder öffnen Sie bei Serien die Staffel und Folge.",listOf(
            "OK öffnet den ausgewählten Inhalt. Die Player-Steuerung bietet Pause und Spulen.","Tonspuren und Untertitel wählen, wenn der Inhalt sie anbietet. Trailer können bei passenden Filmen verfügbar sein."),"Wiedergabe / Pause",2),
        V2006GuideLesson(V2006GuideId.SCENE,"EpiScene – Intro und Abspann","Überspringen Sie erkannte Abschnitte einer Serienfolge.",listOf(
            "Bei erkannter Zeitmarke erscheint ein Überspringen-Hinweis.","Bestätigen Sie den Hinweis. Ohne passende Zeitmarke läuft die Folge normal weiter."),"Intro überspringen",2),
        V2006GuideLesson(V2006GuideId.COLLECTIONS,"Favoriten und Weitersehen","Ihre persönlichen Inhalte sind schneller wieder erreichbar.",listOf(
            "Markieren Sie Sender oder Inhalte als Favoriten, wo das Sternsymbol angeboten wird.","Öffnen Sie Favoriten oder die zuletzt angesehenen Inhalte über die Startseite oder den jeweiligen Bereich."),"Favorit umschalten",2),
        V2006GuideLesson(V2006GuideId.PLAYLIST,"Playlist wechseln","Jede Playlist hat ihre eigenen Sender, Videotheken und Programmdaten.",listOf(
            "Aktive Playlist auswählen oder über Einstellungen → Playlists verwalten wechseln.","Unter Smart-Funktionen lässt sich das EPG-Land je Playlist einstellen. Ablaufdaten erscheinen, wenn der Anbieter sie liefert."),"Playlist wechseln",2),
        V2006GuideLesson(V2006GuideId.SENIOR,"Seniorenmodus und Smart-Funktionen","Große Schrift, gut erkennbare Kacheln und eine übersichtliche Bedienung.",listOf(
            "Den Seniorenmodus in den Einstellungen ein- oder ausschalten.","EpiSmartStream, Smart Sport und Smart On Demand können einzeln aktiviert werden."),"Ansicht wechseln",2),
        V2006GuideLesson(V2006GuideId.SETTINGS,"Einstellungen und App-Updates","Passen Sie die App an Ihre Bedürfnisse an.",listOf(
            "Audiosprache, Untertitel, Kindersicherung und – falls verfügbar – VPN in den Einstellungen verwalten.","Mit App-Update nach neuen Versionen suchen. EpiGuide lässt sich jederzeit erneut öffnen."),"Einstellungsbeispiel wechseln",3)
    )
    val updateIds=listOf(V2006GuideId.REMOTE,V2006GuideId.EPG,V2006GuideId.STREAM,V2006GuideId.SENIOR)
    fun chapters(manual:Boolean,seen:Int):List<V2006GuideLesson> = if(manual || seen==0)lessons else updateIds.map{ id->lessons.first{it.id==id} }
    fun nextPhase(lesson:V2006GuideLesson,phase:Int)=(phase.coerceIn(0,lesson.phases-1)+1)%lesson.phases
    fun nextPage(index:Int,count:Int):Int?=(index+1).takeIf{it in 0 until count}
    fun previousPage(index:Int):Int?=(index-1).takeIf{it>=0}
}
