package de.epimediahub.app.data

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

internal data class V2100Settings(
    val senior:Boolean?=null, val smartStream:Boolean?=null, val smartOnDemand:Boolean?=null,
    val episcene:Boolean?=null, val technicalLock:Boolean?=null, val playerProfile:String?=null
) {
    companion object {
        val boolKeys=setOf("senior","smart_stream","smart_on_demand","episcene","technical_lock")
        val profiles=setOf("auto","compatibility","low_memory")
        fun parse(json:JSONObject):V2100Settings?=runCatching {
            val keys=json.keys().asSequence().toSet()
            require(keys.all{it in boolKeys || it=="player_profile"})
            fun boolean(key:String):Boolean?=if(json.has(key))json.get(key) as Boolean else null
            val profile=if(json.has("player_profile"))(json.get("player_profile") as String).also{require(it in profiles)}else null
            V2100Settings(boolean("senior"),boolean("smart_stream"),boolean("smart_on_demand"),
                boolean("episcene"),boolean("technical_lock"),profile)
        }.getOrNull()
    }
    fun json()=JSONObject().also { out ->
        senior?.let{out.put("senior",it)};smartStream?.let{out.put("smart_stream",it)}
        smartOnDemand?.let{out.put("smart_on_demand",it)};episcene?.let{out.put("episcene",it)}
        technicalLock?.let{out.put("technical_lock",it)};playerProfile?.let{out.put("player_profile",it)}
    }
    fun matching(desired:V2100Settings):Set<String> {
        val current=json();val target=desired.json()
        return desired.keys().filterTo(mutableSetOf()){current.has(it) && current.get(it)==target.get(it)}
    }
    fun keys():Set<String> = buildSet {
        if(senior!=null)add("senior")
        if(smartStream!=null)add("smart_stream")
        if(smartOnDemand!=null)add("smart_on_demand")
        if(episcene!=null)add("episcene")
        if(technicalLock!=null)add("technical_lock")
        if(playerProfile!=null)add("player_profile")
    }
}

/** Main-thread effective overlay. Base user settings are never overwritten.
 * Withdrawn policy is removed only at a safe home screen, not mid-playback.
 * A local recovery suppresses the failed revision until an admin supplies a newer one. */
internal object V2100RemoteState {
    private val state=MutableStateFlow(V2100Settings())
    val settings=state.asStateFlow()
    val current get()=state.value
    private var owner=""
    private var revision=-1L
    private var rejected=-1L
    private var lastGood=V2100Settings()
    private var commandProfile:String?=null
    private var prefs:android.content.SharedPreferences?=null
    private var active=false
    fun attach(context:Context){
        if(prefs==null)prefs=context.applicationContext.getSharedPreferences("epicare_last_good_v1",Context.MODE_PRIVATE)
    }
    fun bind(token:String) {
        val hash=V2100CareProtocol.audience(token)
        if(hash==owner)return
        owner=hash;revision=-1;rejected=-1;lastGood=V2100Settings();commandProfile=null;state.value=V2100Settings();active=false
        val p=prefs
        if(p!=null && p.getString("owner",null)==hash){
            rejected=p.getLong("rejected",-1)
            lastGood=runCatching{V2100Settings.parse(JSONObject(p.getString("good","{}")))}.getOrNull()?:V2100Settings()
        }else p?.edit()?.clear()?.putString("owner",hash)?.apply()
    }
    fun apply(token:String,rev:Long,desired:V2100Settings):Set<String>? {
        bind(token)
        if(rev<revision)return null
        active=true
        if(rev<=rejected){
            state.value=lastGood
            return lastGood.matching(desired)
        }
        if(rev>revision){commandProfile=null;revision=rev}
        state.value=if(commandProfile!=null)desired.copy(playerProfile=commandProfile)else desired
        return state.value.matching(desired)
    }
    fun clear() { state.value=V2100Settings();commandProfile=null;active=false }
    fun markGood(){
        if(!active)return
        lastGood=state.value
        prefs?.edit()?.putString("owner",owner)?.putString("good",lastGood.json().toString())?.apply()
    }
    fun restore():Boolean {
        if(!active)return false
        val next=maxOf(revision,rejected)
        if(prefs?.edit()?.putString("owner",owner)?.putLong("rejected",next)?.commit()==false)return false
        rejected=next;commandProfile=null;state.value=lastGood
        return true
    }
    fun profile(value:String):Boolean{
        if(!active || value !in V2100Settings.profiles)return false
        commandProfile=value;state.value=state.value.copy(playerProfile=value);return true
    }
}

internal data class V2100Command(val id:String,val action:String,val profile:String?,val expires:Long) {
    companion object {
        private val actions=setOf("diagnose","refresh_playlist","refresh_epg","refresh_vod","restore_good","set_player_profile","clear_owned_cache")
        fun parse(o:JSONObject,now:Long):V2100Command?=runCatching {
            require(o.keys().asSequence().toSet()==setOf("id","action","params","expires"))
            val id=o.get("id") as String;require(id.matches(Regex("[0-9a-f]{32}")))
            val action=o.get("action") as String;require(action in actions)
            val date=o.get("expires");require(date is Int || date is Long)
            val expires=(date as Number).toLong();require(expires in (now+1)..(now+86400))
            val params=o.getJSONObject("params")
            val profile=if(action=="set_player_profile") {
                require(params.keys().asSequence().toSet()==setOf("profile"))
                (params.get("profile") as String).also{require(it in V2100Settings.profiles)}
            }else {require(params.length()==0);null}
            V2100Command(id,action,profile,expires)
        }.getOrNull()
    }
}

/** Device permission belongs to the exact pairing, never to an Android installation
 * after re-pairing. Remote permission and monitoring consent are independent. */
internal class V2100LocalConsent(context:Context) {
    private val prefs=context.applicationContext.getSharedPreferences("epicare_permission_v1",Context.MODE_PRIVATE)
    @Synchronized fun allowed(token:String,key:String):Boolean {
        require(key in setOf("remote","monitor"))
        return prefs.getString("owner",null)==V2100CareProtocol.audience(token) && prefs.getBoolean(key,false)
    }
    @Synchronized fun set(token:String,key:String,value:Boolean):Boolean {
        require(key in setOf("remote","monitor"))
        val hash=V2100CareProtocol.audience(token)
        val edit=prefs.edit()
        if(prefs.getString("owner",null)!=hash)edit.clear().putString("owner",hash)
        return edit.putBoolean(key,value).commit()
    }
}

/** Record intent durably before any effect. Replayed claims never execute again.
 * A crash after begin but before completion is deliberately not auto-replayed. */
internal class V2100CommandJournal(context:Context) {
    private val prefs=context.applicationContext.getSharedPreferences("epicare_commands_v1",Context.MODE_PRIVATE)
    private fun read(token:String,now:Long):List<JSONObject>{
        val hash=V2100CareProtocol.audience(token)
        if(prefs.getString("owner",null)!=hash){prefs.edit().clear().putString("owner",hash).commit();return emptyList()}
        val a=runCatching{JSONArray(prefs.getString("entries","[]"))}.getOrElse{JSONArray()}
        return (0 until minOf(a.length(),128)).mapNotNull{a.optJSONObject(it)?.takeIf{e->e.optLong("expires")>now}}
    }
    private fun save(values:List<JSONObject>)=prefs.edit().putString("entries",JSONArray(values).toString()).commit()
    @Synchronized fun begin(token:String,command:V2100Command,now:Long):Boolean{
        val entries=read(token,now)
        if(entries.size>=128 || entries.any{it.optString("id")==command.id} || command.expires<=now)return false
        return save(entries+JSONObject().put("id",command.id).put("expires",command.expires))
    }
    @Synchronized fun finish(token:String,command:V2100Command,result:String,diag:JSONObject?,now:Long):Boolean{
        if(prefs.getString("owner",null)!=V2100CareProtocol.audience(token))return false
        require(result in setOf("success","failed"))
        val entries=read(token,now)
        val item=entries.firstOrNull{it.optString("id")==command.id}?:return false
        if(item.has("result"))return item.optString("result")==result
        item.put("result",result)
        if(diag!=null)item.put("diagnostic",diag)
        return save(entries)
    }
    @Synchronized fun completed(token:String,now:Long):List<JSONObject> = read(token,now).filter{it.has("result")}.map{
        JSONObject().put("id",it.getString("id")).put("result",it.getString("result")).also{out->it.optJSONObject("diagnostic")?.let{d->out.put("diagnostic",d)}}
    }
    // Retain completed IDs until expiration, even after the response is acknowledged.
    @Synchronized fun ack(token:String,id:String,now:Long) {
        if(prefs.getString("owner",null)!=V2100CareProtocol.audience(token))return
        val entries=read(token,now)
        entries.firstOrNull{it.optString("id")==id}?.apply{remove("result");remove("diagnostic")}
        save(entries)
    }
}

/** Never execute commands in the network or background thread. Fresh signed
 * claim, durable journal and final foreground/idle checks precede execution. */
internal class V2100RemoteCoordinator(private val client:V2100CareClient,private val journal:V2100CommandJournal) {
    private var lastAck:String?=null
    fun invalidate(){lastAck=null}
    suspend fun step(token:String,allowed:()->Boolean,idle:()->Boolean,
        seniorManaged:()->Boolean={false},
        execute:(V2100Command)->Boolean):Boolean {
        if(!allowed() || !idle() || client.token!=token)return false
        val poll=client.poll(token)?:return false
        val snapshot=poll.first.payload as? JSONObject?:return false
        val commands=poll.second.payload as? JSONArray?:return false
        if(snapshot.optJSONObject("flags")?.optBoolean("remote")!=true || snapshot.optBoolean("remote_allowed")!=true)return false
        val config=V2100Settings.parse(snapshot.optJSONObject("config")?:return false)?:return false
        val rev=snapshot.get("revision") as? Number?:return false
        fun fresh(lease:V2100Lease)=System.currentTimeMillis()/1000<lease.expires
        if(!allowed() || !idle() || !fresh(poll.first) || client.token!=token)return false
        val applied=V2100RemoteState.apply(token,rev.toLong(),if(seniorManaged())config.copy(senior=null)else config)
        if(applied!=null){
            val marker=V2100CareProtocol.audience(token)+":"+rev.toLong()+":"+applied.sorted().joinToString(",")
            // Refresh the acknowledgement on reconnect or periodically; no raw local preferences sent.
            if(lastAck!=marker && client.request(token,"config_ack",JSONObject().put("revision",rev.toLong()).put("applied",JSONArray(applied.sorted())))?.optBoolean("ok")==true)
                lastAck=marker
        }
        // Pending completion records are safe to retransmit; never execute them again.
        val completed=withContext(Dispatchers.IO){journal.completed(token,System.currentTimeMillis()/1000)}
        for(result in completed.take(3)){
            if(!allowed() || !idle() || client.token!=token)break
            if(client.request(token,"complete",result)?.optBoolean("ok")==true)
                withContext(Dispatchers.IO){journal.ack(token,result.getString("id"),System.currentTimeMillis()/1000)}
        }
        if(!allowed() || !idle() || !fresh(poll.second) || client.token!=token)return true
        val command=(0 until commands.length()).mapNotNull{i->commands.optJSONObject(i)?.let{V2100Command.parse(it,System.currentTimeMillis()/1000)}}.firstOrNull()
            ?:return true
        val claim=client.claim(token,command.id)?:return true
        val received=V2100Command.parse(claim.payload as? JSONObject?:return true,System.currentTimeMillis()/1000)
        if(received!=command || !fresh(claim) || !allowed() || !idle() || client.token!=token)return true
        val started=withContext(Dispatchers.IO){journal.begin(token,command,System.currentTimeMillis()/1000)}
        if(!started)return true
        val permitted=allowed() && idle() && fresh(claim) && client.token==token
        val diag=if(permitted && command.action=="diagnose")client.diagnostic(false)else null
        val success=permitted && (if(command.action=="diagnose")diag!=null else runCatching{execute(command)}.getOrDefault(false))
        val result=if(success)"success" else "failed"
        val recorded=withContext(Dispatchers.IO){journal.finish(token,command,result,diag,System.currentTimeMillis()/1000)}
        if(recorded && allowed() && client.token==token){
            val payload=JSONObject().put("id",command.id).put("result",result)
            if(diag!=null)payload.put("diagnostic",diag)
            if(client.request(token,"complete",payload)?.optBoolean("ok")==true)
                withContext(Dispatchers.IO){journal.ack(token,command.id,System.currentTimeMillis()/1000)}
        }
        return true
    }
}
