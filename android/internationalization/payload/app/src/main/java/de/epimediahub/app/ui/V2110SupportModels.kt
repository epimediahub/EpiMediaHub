package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.json.JSONObject

/** Only display labels chosen by the customer, never stream URLs or credentials. */
internal data class V2110CareSubject(val kind:String,val title:String="",val playlist:String="",val season:Int=0,val episode:Int=0) {
    companion object {
        private val unsafe=Regex("""(?i)://|\bwww\.|[\w.+-]+@[\w-]+\.|\b\d{1,3}(?:\.\d{1,3}){3}\b|(?:pass(?:wor[dt])?|kennwort|user(?:name)?|benutzername|token|api.?key)\s*[:=]|\bget\.php\b|\.m3u""")
        fun clean(value:String,max:Int):String {
            val text=value.trim().replace(Regex("\\s+")," ")
            return text.takeIf{it.length<=max && it.none{c->c.isISOControl()} && !unsafe.containsMatchIn(it)}.orEmpty()
        }
        fun of(item:MediaEntry,playlist:String):V2110CareSubject {
            val kind=when(item.kind){MediaKind.LIVE->"live";MediaKind.MOVIE->"movie";MediaKind.SERIES->"series";MediaKind.EPISODE->"episode"}
            val title=if(item.kind==MediaKind.EPISODE && item.categoryId.isNotBlank() && item.categoryId.any{it.isLetter()} && !item.name.contains(item.categoryId,true))
                item.categoryId+" · "+item.name else item.name
            return V2110CareSubject(kind,if(item.adult) "" else clean(title,160),clean(playlist,80),item.season,item.episode)
        }
    }
    fun context(scope:String,include:Boolean,issue:String,expected:String="unknown",actual:String="unknown"):JSONObject =
        JSONObject().put("kind",kind).put("scope",scope).apply {
            if(include){
                if(title.isNotBlank())put("title",title)
                if(playlist.isNotBlank())put("playlist",playlist)
                if(kind in setOf("series","episode")){
                    if(season in 1..10000)put("season",season)
                    if(episode in 1..10000)put("episode",episode)
                }
            }
            if(issue=="wrong_language"){put("expected",expected);put("actual",actual)}
        }
}
internal val v2110LanguageLabels=linkedMapOf("de" to "Deutsch","en" to "Englisch","it" to "Italienisch",
    "tr" to "Türkisch","pl" to "Polnisch","es" to "Spanisch","fr" to "Französisch","pt" to "Portugiesisch",
    "ar" to "Arabisch","ru" to "Russisch","sq" to "Albanisch","hr" to "Kroatisch","sr" to "Serbisch",
    "el" to "Griechisch","nl" to "Niederländisch","other" to "Andere Sprache","unknown" to "Weiß nicht")
internal val v2110QuestionLabels=mapOf("one_channel" to "Betrifft es nur diesen Sender?","still" to "Besteht das Problem noch?",
    "all_channels" to "Sind alle Sender betroffen?","other_apps" to "Funktionieren andere Apps mit Internet?",
    "restarted" to "Hast du das Gerät schon neu gestartet?","since_update" to "Trat es nach einem Update auf?",
    "other_title" to "Startet ein anderer Film?","vpn_off" to "Geht es ohne VPN?","loud" to "Ist der Ton am Fernseher eingeschaltet?")
internal fun v2110ScopeLabel(scope:String,live:Boolean):String=epiText(when(scope){
    "single"->if(live)"Nur dieser Sender" else "Nur dieser Inhalt"
    "multiple"->if(live)"Mehrere Sender" else "Mehrere Inhalte"
    "all"->if(live)"Alle Sender" else "Alle Inhalte"
    "season"->"Ganze Staffel";"series"->"Ganze Serie";else->"Weiß nicht"
})
internal data class V2110Case(val id:String,val issue:String,val state:String,val title:String,val scope:String,val live:Boolean,val questionId:String="",val question:String="") {
    companion object {
        fun parse(o:JSONObject):V2110Case? {
            val id=o.optString("id")
            val issue=o.optString("issue")
            if(!id.matches(Regex("[a-f0-9]{32}")) || issue !in de.epimediahub.app.data.V2100CareProtocol.issues)return null
            val q=o.optJSONObject("question")
            val qid=q?.optString("id").orEmpty().takeIf{it.matches(Regex("[a-f0-9]{32}"))}.orEmpty()
            val ctx=o.optJSONObject("context")
            return V2110Case(id,issue,o.optString("state",o.optString("status")),ctx?.optString("title").orEmpty(),
                ctx?.optString("scope").orEmpty(),ctx?.optString("kind")=="live",qid,
                v2110QuestionLabels[q?.optString("template").orEmpty()].orEmpty())
        }
    }
}
internal data class V2110Notice(val id:String,val title:String,val body:String,val interrupt:Boolean,val expires:Long) {
    companion object {
        fun parse(snapshot:JSONObject?,now:Long):List<V2110Notice> {
            val rows=snapshot?.optJSONArray("notices")?:return emptyList()
            return (0 until minOf(rows.length(),5)).mapNotNull{ i->
                val o=rows.optJSONObject(i)?:return@mapNotNull null
                val id=o.optString("id");val title=o.optString("title");val body=o.optString("body")
                val mode=o.optString("mode");val expires=o.optLong("expires")
                if(!id.matches(Regex("[a-f0-9]{32}")) || title.length !in 1..80 || body.length !in 1..600 ||
                    mode !in setOf("normal","interrupt") || expires<=now)return@mapNotNull null
                V2110Notice(id,title,body,mode=="interrupt",expires)
            }.distinctBy{it.id}
        }
    }
}

internal data class V2110AudioChoice(val language:String,val label:String,val select:()->Unit)
internal fun v2110AudioCode(value:String):String {
    val key=value.lowercase(java.util.Locale.ROOT).substringBefore('-').substringBefore('_')
    return mapOf("eng" to "en","deu" to "de","ger" to "de","ita" to "it","tur" to "tr","pol" to "pl","spa" to "es","fra" to "fr","fre" to "fr","por" to "pt","ara" to "ar","rus" to "ru","alb" to "sq","sqi" to "sq","hrv" to "hr","srp" to "sr","ell" to "el","gre" to "el","nld" to "nl","dut" to "nl")[key]?:key
}
