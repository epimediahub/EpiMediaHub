package de.epimediahub.app.ui
import de.epimediahub.app.model.*
import java.text.Normalizer
import java.util.Locale
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

internal data class V1102Offer(val programme:EpgItem,val media:MediaEntry,val episodes:List<MediaEntry> = emptyList(),
    val source:String,val key:String)
internal object V1102Match {
    private val format=Regex("""(?i)\s*[\[(](?:19\d{2}|20\d{2}|4K|UHD|FHD|HD|SD)[\])]\s*$""")
    private val year=Regex("""(?<!\d)(?:19\d{2}|20\d{2})(?!\d)""")
    private val episode=Regex("""(?i)\bS(\d{1,2})\s*E(\d{1,3})\b""")
    private val episodeLong=Regex("""(?i)\b(?:Staffel|Season|Stagione)\s*(\d{1,2})\s*[,.:/-]?\s*(?:Folge|Episode|Episodio)\s*(\d{1,3})\b""")
    private val punctuation=Regex("""[^\p{L}\p{N}]+""")
    fun title(s:String):String {
        var t=s.trim()
        repeat(3){t=format.replace(t,"").trim()}
        return Normalizer.normalize(t,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace(punctuation," ").trim()
    }
    fun episodeNumbers(e:EpgItem):Pair<Int,Int>?{
        val hits=listOf(e.title,e.description).flatMap { s ->
            listOf(episode,episodeLong).flatMap { r->r.findAll(s).mapNotNull{m->
                val a=m.groupValues[1].toIntOrNull();val b=m.groupValues[2].toIntOrNull()
                if(a!=null && b!=null && a>0 && b>0)a to b else null
            }.toList() }
        }.distinct()
        return hits.singleOrNull()
    }
    fun seriesTitle(e:EpgItem):String {
        val marker=episode.find(e.title)?:episodeLong.find(e.title)
        return title(if(marker!=null)e.title.substring(0,marker.range.first) else e.title)
    }
    fun yearOf(s:String)=year.find(s)?.value
    suspend fun unique(entries:Sequence<MediaEntry>,target:String,kind:MediaKind,expectedYear:String?=null):MediaEntry?{
        if(target.length<4)return null
        var found:MediaEntry?=null;var scanned=0
        for(item in entries){
            if(++scanned%128==0)currentCoroutineContext().ensureActive()
            if(scanned>100_000)return null
            if(item.kind!=kind || title(item.name)!=target)continue
            val candidateYear=yearOf(item.year)?:yearOf(item.name)
            if(expectedYear!=null && candidateYear!=expectedYear)continue
            if(found!=null && found.id!=item.id)return null
            found=item
        }
        return found
    }
    fun publicMatch(e:EpgItem,item:MediaEntry,timestamp:Long,duration:Long):Boolean{
        if(title(e.title)!=title(item.name) || duration<=0 || timestamp<=0)return false
        val length=e.end-e.start
        return kotlin.math.abs(timestamp-e.start)<=3600 && length>0 &&
            duration>=length*8/10 && duration<=length*12/10
    }
}
