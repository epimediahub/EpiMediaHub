package de.epimediahub.app.data

import android.os.SystemClock
import org.json.JSONObject
import java.util.UUID

/** Uses signed policy and explicit monitoring consent. Queue is bounded,
 * memory-only, and tied to the exact pairing, never raw profile/stream IDs. */
internal object V2130CareAgent {
    private fun id()=UUID.randomUUID().toString().replace("-","")
    private val pending=ArrayDeque<V2130RepairEngine.Event>()
    private val engine=V2130RepairEngine(SystemClock::elapsedRealtime,::id){ e ->
        if(pending.size<96)pending.addLast(e)
    }
    private var owner=""
    private var active=false
    private var until=0L
    private var lastExecution:Long?=null
    private val implemented=setOf("refresh_vod","refresh_epg","refresh_playlist","retry_network","reduce_cache","vpn_reconnect","stream_alternative","player_compatibility","restore_good")
    private val idleActions=implemented-setOf("stream_alternative","player_compatibility")
    @Synchronized fun clear(){
        pending.clear();engine.clear();owner="";active=false;until=0L
    }
    @Synchronized fun configure(token:String,lease:V2100Lease?,monitor:Boolean) {
        val hash=V2100CareProtocol.audience(token)
        if(hash!=owner){clear();owner=hash}
        val obj=lease?.payload as? JSONObject
        val remaining=((lease?.expires?:0)-System.currentTimeMillis()/1000).coerceIn(0,30)
        active=monitor && remaining>0 && obj?.optBoolean("enabled")==true
        until=SystemClock.elapsedRealtime()+remaining*1000
        if(!active){engine.clear();pending.clear();return}
        val permitted=obj?.optJSONObject("actions")
        val actions=implemented.filter{permitted?.optBoolean(it)==true}.toSet()
        engine.configure(true,actions)
    }
    @Synchronized fun enabled()=active && SystemClock.elapsedRealtime()<until
    @Synchronized fun failure(profile:String,component:String,problem:String):Boolean {
        if(!enabled())return false
        engine.detect(V2130RepairEngine.Scope(profile,component),problem)
        return true
    }
    @Synchronized fun observation(profile:String,component:String,healthy:Boolean){
        if(enabled()) engine.observation(V2130RepairEngine.Scope(profile,component),healthy)
    }
    /** Only explicit upstream 502/503/504 from every metadata endpoint
     * qualifies. DNS, credential failures, missing EPG and playback errors do not. */
    @Synchronized fun provider(profile:String,component:String,server:String,healthy:Boolean) {
        if(!enabled())return
        val host=runCatching{java.net.IDN.toASCII(java.net.URI(server).host.trimEnd('.')).lowercase(java.util.Locale.ROOT)}.getOrNull()
            ?.takeIf{it.isNotBlank()}?:return
        val digest=V2100CareProtocol.hash(host.toByteArray(Charsets.UTF_8))
        val scope=V2130RepairEngine.Scope(profile,"provider:"+component+":"+digest)
        if(healthy)engine.observation(scope,true) else engine.detect(scope,"provider",digest)
    }
    @Synchronized fun execute(profile:String,idle:Boolean,execute:(V2130RepairEngine.Ticket)->Boolean) {
        if(!enabled() || pending.size>88 || lastExecution?.let{SystemClock.elapsedRealtime()-it<20*60_000L}==true)return
        val t=engine.next(profile,idle,idleActions)?:return
        lastExecution=SystemClock.elapsedRealtime()
        val ok=runCatching{execute(t)}.getOrDefault(false)
        engine.applied(t,ok)
    }
    @Synchronized fun complete(ticket:V2130RepairEngine.Ticket,healthy:Boolean){
        if(enabled())engine.complete(ticket,healthy)
    }
    /** Existing player recovery may run independently of EpiCare. If the
     * intelligence action is allowed, journal it; otherwise just observe. */
    @Synchronized fun existing(profile:String,component:String,problem:String,accepted:Boolean){
        if(!enabled())return
        val scope=V2130RepairEngine.Scope(profile,component)
        engine.existing(scope,problem)?.let{engine.applied(it,accepted)}
    }
    @Synchronized fun playerFailure(profile:String,component:String,problem:String) {
        if(enabled()){
            val scope=V2130RepairEngine.Scope(profile,component)
            engine.detect(scope,problem)
            engine.observation(scope,false)
        }
    }
    @Synchronized fun payload(token:String):List<JSONObject> {
        if(!enabled() || owner!=V2100CareProtocol.audience(token))return emptyList()
        engine.expire()
        return pending.take(3).map{e->JSONObject().put("id",e.id).put("episode",e.episode)
            .put("problem",e.problem).put("action",e.action).put("stage",e.stage).put("provider",e.provider)}
    }
    @Synchronized fun ack(token:String,id:String){
        if(owner==V2100CareProtocol.audience(token) && pending.firstOrNull()?.id==id)pending.removeFirst()
    }
}
