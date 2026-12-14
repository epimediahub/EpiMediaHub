package de.epimediahub.app.ui

internal object V1108DemandPolicy {
    private val broadcastPrefix=Regex("""(?i)^\s*(?:spielfilm|fernsehfilm|kinofilm|film|film tv|cinema)\s*:\s*""")
    fun eventKey(title:String):String=V1104MovieIndex.key(broadcastPrefix.replace(title,""))
    fun reuse(active:Boolean,ready:Long,started:Long,now:Long):Boolean =
        active || (if(ready>0)now-ready<600_000L else now-started<15_000L)
}
