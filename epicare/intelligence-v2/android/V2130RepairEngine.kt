package de.epimediahub.app.data

/** Process-local, single-scope repair journal. No disk deletion, network retry,
 * player creation, URL or media identity leaves this policy. */
internal class V2130RepairEngine(
    private val now:()->Long,
    private val id:()->String,
    private val emit:(Event)->Unit
) {
    data class Scope(val profile:String,val component:String)
    data class Event(val id:String,val episode:String,val problem:String,val action:String,val stage:String,val provider:String="")
    data class Ticket(val episode:String,val scope:Scope,val problem:String,val action:String,val provider:String="")
    private data class Case(val ticket:Ticket,var state:String,var at:Long)
    private val cases=linkedMapOf<Scope,Case>()
    private var lastAttempt:Long?=null
    private var actions:Set<String> = emptySet()
    private var enabled=false
    private val supported=mapOf("vod" to "refresh_vod", "epg" to "refresh_epg","playlist" to "refresh_playlist",
        "decoder" to "player_compatibility","memory" to "reduce_cache","vpn" to "vpn_reconnect",
        "configuration" to "restore_good","stream" to "stream_alternative","network" to "retry_network")
    fun configure(enabled:Boolean,actions:Set<String>) {
        this.enabled=enabled;this.actions=actions
        if(!enabled) { cases.clear();lastAttempt=null }
    }
    fun clear(){cases.clear();lastAttempt=null;enabled=false;actions=emptySet()}
    private fun transition(c:Case,state:String) {
        c.state=state;c.at=now()
        emit(Event(id(),c.ticket.episode,c.ticket.problem,c.ticket.action,state,c.ticket.provider))
    }
    /** A caller must supply confirmed evidence, never simply a missing menu
     * value or transient timeout. New repeats are coalesced by local scope. */
    fun detect(scope:Scope,problem:String,provider:String=""):Boolean {
        if(!enabled || scope.profile.isBlank() || scope.component.isBlank() || scope in cases || cases.size>=16)return false
        val action=supported[problem]?.takeIf{it in actions}?:"none"
        val c=Case(Ticket(id(),scope,problem,action,provider),"detected",now())
        cases[scope]=c
        transition(c,"detected")
        if(action=="none")transition(c,"unresolved")
        return true
    }
    /** Only the adapter's explicitly supported actions may be taken here.
     * Foreground player failover remains under SmartStream, independently. */
    fun next(activeProfile:String,idle:Boolean,implemented:Set<String>):Ticket? {
        expire()
        if(!enabled || !idle || activeProfile.isBlank() || lastAttempt?.let{now()-it<20*60_000L}==true ||
            cases.values.any{it.state=="started" || it.state=="applied"})return null
        val c=cases.values.firstOrNull{it.state=="detected" && it.ticket.scope.profile==activeProfile &&
            it.ticket.action in implemented && it.ticket.action in actions}?:return null
        lastAttempt=now();transition(c,"started")
        return c.ticket
    }
    /** Journal an already-authorized player failover (existing SmartStream or
     * compatibility engine). No second playback is created by the journal. */
    fun existing(scope:Scope,problem:String):Ticket? {
        if(!enabled)return null
        if(scope !in cases)detect(scope,problem)
        val c=cases[scope]?:return null
        if(c.state!="detected" || c.ticket.action !in actions)return null
        transition(c,"started")
        return c.ticket
    }
    fun complete(ticket:Ticket,healthy:Boolean) {
        if(cases[ticket.scope]?.ticket==ticket)observation(ticket.scope,healthy)
    }
    fun applied(ticket:Ticket,accepted:Boolean) {
        val c=cases[ticket.scope]?.takeIf{it.ticket==ticket && it.state=="started"}?:return
        transition(c,if(accepted)"applied" else "failed")
    }
    /** Success is a fresh, scoped postcondition from the actual producer.
     * A command return code on its own cannot emit verified. */
    fun observation(scope:Scope,healthy:Boolean) {
        val c=cases[scope]?:return
        if(healthy && c.state=="applied") {
            transition(c,"verified");cases.remove(scope)
        } else if(healthy && c.state in setOf("detected","failed","unresolved")) {
            transition(c,"recovered");cases.remove(scope)
        } else if(!healthy && c.state=="applied")transition(c,"failed")
    }
    fun expire() {
        cases.values.toList().forEach { c ->
            val age=now()-c.at
            if(c.state=="applied" && age>=10*60_000L)transition(c,"unresolved")
            else if(c.state=="detected" && age>=20*60_000L)transition(c,"unresolved")
            else if(c.state in setOf("unresolved","failed") && age>=24*60*60_000L)cases.remove(c.ticket.scope)
        }
    }
}
