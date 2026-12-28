package de.epimediahub.app.data

import android.os.SystemClock
import org.json.JSONObject
import java.util.UUID

/** Explicit opt-in; closed vocabulary, no exception messages, user/media IDs,
 * URLs, titles, fingerprints or IP addresses. In-memory, bounded, rate-limited. */
internal object V2100Telemetry {
    private val events=setOf("app_started","app_crash","playback_error","smart_switch","repair_ok","repair_failed","network_error","playlist_error")
    private val errors=setOf("none","offline","dns","timeout","http_auth","http_forbidden","http_unavailable","decoder","buffering","storage","unknown")
    private var owner=""
    private var enabled=false
    private var startedOwner=""
    private val queue=ArrayDeque<JSONObject>()
    private val last=mutableMapOf<String,Long>()
    @Synchronized fun configure(token:String?,allow:Boolean) {
        val hash=token?.let{V2100CareProtocol.audience(it)}.orEmpty()
        if(hash!=owner || !allow){queue.clear();last.clear()}
        owner=hash;enabled=allow && hash.isNotEmpty()
        if(enabled && startedOwner!=hash){startedOwner=hash;record("app_started","none")}
    }
    @Synchronized fun record(event:String,error:String) {
        if(!enabled || event !in events || error !in errors)return
        val now=SystemClock.elapsedRealtime()
        val key="$event:$error"
        if(last[key]?.let{now-it<60000}==true)return
        last[key]=now
        if(queue.size>=32)queue.removeFirst()
        queue.addLast(JSONObject().put("id",UUID.randomUUID().toString().replace("-","")).put("event",event).put("error",error))
    }
    @Synchronized fun next(token:String):List<JSONObject> =
        if(enabled && owner==V2100CareProtocol.audience(token))queue.take(3).map{JSONObject(it.toString())}else emptyList()
    @Synchronized fun ack(token:String,id:String){
        if(owner==V2100CareProtocol.audience(token))queue.removeAll{it.optString("id")==id}
    }
}
