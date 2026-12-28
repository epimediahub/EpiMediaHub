package de.epimediahub.app.ui

import de.epimediahub.app.model.*
import java.text.Normalizer
import java.util.Locale
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

/** One bounded, cancellable index for the active catalogue. Never fetches or starts playback. */
internal class V1104MovieIndex private constructor(private val rows:Map<String,List<MediaEntry>>, val size:Int){
    data class Result(val media:MediaEntry?,val reason:String)
    companion object {
        private val country=Regex("""(?i)^\s*(?:\[(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\]|(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[:|])\s*""")
        private val format=Regex("""(?i)(?:\s*[-|·]\s*|\s+|\s*[\[(])(?:4K|8K|UHD|FHD|FULL\s*HD|HD|SD|RAW|VIP|HEVC|H\.?26[45]|HDR10?|2160p|1080p|720p)\s*[\])]?[\s]*$""")
        private val yearEnd=Regex("""\s*(?:\((19\d{2}|20\d{2})\)|\[(19\d{2}|20\d{2})\])\s*$""")
        private val yearText=Regex("""(?i)\b(?:jahr|release|erschienen|anno|year)\s*[: ]\s*(19\d{2}|20\d{2})\b""")
        private val marks=Regex("""\p{M}+""")
        private val punctuation=Regex("""[^\p{L}\p{N}]+""")
        // Deliberately small, exact movie-specific aliases, not franchise-wide fuzzy matching.
        private val aliases=listOf(
            listOf("fast five","fast and furious 5","fast furious 5","fast and furious five"),
            listOf("fast and furious 6","fast furious 6"),
            listOf("furious 7","fast and furious 7","fast furious 7"),
            listOf("the fate of the furious","fast and furious 8","fast furious 8"),
            listOf("f9","fast and furious 9","fast furious 9","fast and furious 9 the fast saga"),
            listOf("fast x","fast and furious 10","fast furious 10"),
            listOf("the fast and the furious tokyo drift","fast and furious tokyo drift","fast and furious 3 tokyo drift"),
            listOf("the dark knight rises","il cavaliere oscuro il ritorno"),
            listOf("the dark knight","il cavaliere oscuro"),
            listOf("the lord of the rings the fellowship of the ring","der herr der ringe die gefahrten","il signore degli anelli la compagnia dell anello"),
            listOf("the lord of the rings the two towers","der herr der ringe die zwei turme","il signore degli anelli le due torri"),
            listOf("the lord of the rings the return of the king","der herr der ringe die ruckkehr des konigs","il signore degli anelli il ritorno del re")
        ).flatMap{group->group.map{it to group.first()}}.toMap()
        private fun clean(raw:String):String{
            var s=raw.trim()
            repeat(8){s=yearEnd.replace(format.replace(country.replace(s,""),""),"").trim()}
            return Normalizer.normalize(s,Normalizer.Form.NFKD).replace(marks,"").lowercase(Locale.ROOT)
                .replace("&"," and ").replace(punctuation," ").trim()
        }
        internal fun key(raw:String):String{
            val s=clean(raw)
            return aliases[s]?:s
        }
        private fun yearOfName(raw:String):String?{
            var s=raw.trim()
            repeat(5){s=format.replace(s,"").trim()}
            return yearEnd.find(s)?.groupValues?.drop(1)?.firstOrNull{it.isNotBlank()}
        }
        private fun yearOf(m:MediaEntry):String? =
            m.year.takeIf{it.matches(Regex("""(?:19|20)\d{2}"""))}?:yearOfName(m.name)
        private fun id(m:MediaEntry)=m.tmdbId.trim().takeIf{it.matches(Regex("""[1-9]\d{0,9}"""))}
        private fun language(raw:String):String?{
            val match=country.find(raw)?:return null
            return when(val c=match.groupValues.drop(1).firstOrNull{it.isNotBlank()}?.uppercase(Locale.ROOT)){
                "GER"->"DE";"ITA"->"IT";"ENG","UK","US"->"EN";else->c
            }
        }
        private fun quality(raw:String):Int{
            val s=raw.uppercase(Locale.ROOT)
            return when{Regex("""\b(?:4K|UHD|2160P)\b""").containsMatchIn(s)->3
                Regex("""\b(?:FHD|1080P|FULL HD)\b""").containsMatchIn(s)->2
                Regex("""\b(?:HD|720P)\b""").containsMatchIn(s)->1;else->0}
        }
        suspend fun build(entries:List<MediaEntry>):V1104MovieIndex{
            val map=HashMap<String,MutableList<MediaEntry>>()
            var n=0
            for((i,m) in entries.withIndex()){
                if(i%128==0)currentCoroutineContext().ensureActive()
                if(m.kind!=MediaKind.MOVIE || m.streamUrl.isBlank())continue
                val k=key(m.name)
                if(k.length<2)continue
                map.getOrPut(k){ArrayList(1)}.add(m);n++
            }
            return V1104MovieIndex(map,n)
        }
    }
    fun match(event:EpgItem,preferredLanguage:String):Result{
        val k=key(event.title)
        if(k.length<2)return Result(null,"title_missing")
        val matches=rows[k].orEmpty()
        if(matches.isEmpty())return Result(null,"no_title_match")
        val targetYear=yearOfName(event.title)?:yearText.find(event.description)?.groupValues?.get(1)
        val eligible=matches.filter{targetYear==null || yearOf(it)==targetYear}
        if(eligible.isEmpty())return Result(null,"year_mismatch")
        val years=eligible.mapNotNull{yearOf(it)}.distinct()
        val ids=eligible.mapNotNull{ id(it) }.distinct()
        if(years.size>1 || ids.size>1)return Result(null,"ambiguous_identity")
        // Don't collapse unrelated remakes without positive evidence. A single exact match
        // is usable; multiple variants need a shared year or TMDB ID on every candidate.
        if(eligible.size>1 && !(ids.size==1 && eligible.all{id(it)==ids[0]}) &&
            !(years.size==1 && eligible.all{yearOf(it)==years[0]}))return Result(null,"ambiguous_variants")
        val wanted=(language(event.title)?:preferredLanguage).uppercase(Locale.ROOT)
        val sameLanguage=eligible.filter{language(it.name)==wanted}
        val unknown=eligible.filter{language(it.name)==null}
        val choices=if(sameLanguage.isNotEmpty())sameLanguage else unknown
        if(choices.isEmpty())return Result(null,"language_mismatch")
        val best=choices.sortedWith(compareByDescending<MediaEntry>{quality(it.name)}.thenBy{it.id}).first()
        return Result(best,if(ids.isNotEmpty())"match_metadata" else if(years.isNotEmpty())"match_year" else "match_title")
    }
}
