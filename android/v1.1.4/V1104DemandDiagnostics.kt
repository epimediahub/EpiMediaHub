package de.epimediahub.app.ui
import androidx.compose.runtime.*
/** Local, bounded counters. No programme names, stream URLs, credentials or uploads. */
internal object V1104DemandDiagnostics {
    private val counts=linkedMapOf<String,Int>()
    private var lastKey=""
    private var lastReason=""
    private var revision by mutableIntStateOf(0)
    @Synchronized fun record(key:String,reason:String){
        if(key==lastKey && reason==lastReason)return
        lastKey=key;lastReason=reason
        counts[reason]=(counts[reason]?:0)+1
        revision++
    }
    @Composable fun summary():String{
        val r=revision
        return remember(r){synchronized(this){
            if(counts.isEmpty())"Noch keine Prüfung"
            else "Zuletzt: "+label(lastReason)+" · "+counts.entries.joinToString(" | "){label(it.key)+": "+it.value}
        }}
    }
    private fun label(code:String)=when(code){
        "guide_missing"->"EPG fehlt";"guide_conflict"->"EPG-Konflikt";"boundary"->"Sendungsgrenze"
        "not_trusted"->"EPG nicht freigegeben";"no_title_match"->"Titel fehlt"
        "year_mismatch"->"Jahr abweichend";"ambiguous_identity","ambiguous_variants"->"Mehrdeutig"
        "language_mismatch"->"Sprache abweichend";"match_metadata","match_year","match_title"->"Film erkannt"
        "offer_shown"->"Vorschlag angezeigt";"offer_accepted"->"Gestartet";"timeout"->"Katalog-Zeitlimit"
        "error"->"Abruffehler";"parental"->"Jugendschutz";"episode_missing"->"Folge fehlt"
        else->code
    }
}
