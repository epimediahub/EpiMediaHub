package de.epimediahub.app.ui

import android.net.Uri
import android.os.SystemClock
import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.MediaEntry
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

internal data class V1102Guide(val status:String,val events:List<EpgItem> = emptyList(),
    val expires:Long=0,val provider:String="") {
    fun verified(now:Long)=status=="verified" && expires>now &&
        events.count{it.start<=now && now<it.end}==1
}
internal object V1102EpgClient {
    private val lock=Mutex()
    private data class Cached(val result:V1102Guide,val at:Long)
    private val cache=LinkedHashMap<Pair<String,String>,Cached>(32,.75f,true)
    suspend fun lookup(item:MediaEntry):V1102Guide?=withContext(Dispatchers.IO){
        if(!lock.tryLock())return@withContext null
        try {
            val key=item.epgId.take(160) to V1100StationGrouping.displayName(item.name).take(160)
            val now=System.currentTimeMillis()/1000
            val hit=cache[key]
            if(hit!=null && SystemClock.elapsedRealtime()-hit.at<60_000L &&
                (hit.result.status!="verified" || hit.result.verified(now)))return@withContext hit.result
            val url=Uri.parse("https://api.epimediahub.com/v1/smart-epg").buildUpon()
                .appendQueryParameter("epg_id",key.first).appendQueryParameter("name",key.second).build().toString()
            val connection=URL(url).openConnection() as HttpURLConnection
            val data=try {
                connection.connectTimeout=1800;connection.readTimeout=2200;connection.instanceFollowRedirects=false
                if(connection.responseCode!=200)V1102Guide("unavailable")
                else {
                    val bytes=connection.inputStream.use{input->
                        val out=java.io.ByteArrayOutputStream();val buf=ByteArray(4096)
                        while(true){val n=input.read(buf);if(n<0)break
                            if(out.size()+n>96*1024)throw java.io.IOException("EPG too large")
                            out.write(buf,0,n)}
                        out.toString("UTF-8")
                    }
                    val json=JSONObject(bytes);val rows=json.optJSONArray("events")
                    val events=buildList {
                        if(rows!=null)for(i in 0 until minOf(rows.length(),64)){
                            val r=rows.optJSONObject(i)?:continue
                            val start=r.optLong("start");val end=r.optLong("end");val title=r.optString("title").take(300)
                            if(start>0 && end>start && title.isNotBlank())
                                add(EpgItem(title,r.optString("description").take(1000),start,end))
                        }
                    }
                    V1102Guide(json.optString("status"),events,json.optLong("expires"),json.optString("mediathek_provider").take(60))
                }
            }catch(_:java.io.IOException){V1102Guide("unavailable")}
             catch(_:org.json.JSONException){V1102Guide("unavailable")}
             finally{connection.disconnect()}
            cache[key]=Cached(data,SystemClock.elapsedRealtime())
            while(cache.size>64)cache.remove(cache.keys.first())
            data
        }finally{lock.unlock()}
    }
}
internal object V1102EpgPolicy {
    fun effective(external:V1102Guide?,playlist:List<EpgItem>,now:Long):List<EpgItem> =
        if(external?.verified(now)==true)external.events
        else if(external?.status=="conflict")emptyList() else playlist
    // The EPG is still displayed normally; only recommendations are withheld.
    // 120 seconds on either side of a programme boundary covers a 60s delayed stream
    // and allows additional margin for schedule/clock differences.
    const val BOUNDARY_GUARD_SECONDS = 120L
    fun safeForOffer(external:V1102Guide?,now:Long):Boolean {
        if(external?.verified(now)!=true)return false
        val event=external.events.singleOrNull { it.start<=now && now<it.end } ?: return false
        return now-event.start>=BOUNDARY_GUARD_SECONDS &&
            event.end-now>=BOUNDARY_GUARD_SECONDS
    }
}
