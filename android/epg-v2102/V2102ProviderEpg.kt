package de.epimediahub.app.ui

import de.epimediahub.app.data.V163Epg
import de.epimediahub.app.data.V166EpgMerge
import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import java.util.Locale

/** Presentation tolerance for exact titles; never used to authorize automated playback. */
internal object V2102ProviderEpg {
    private val spaces = Regex("\\s+")
    private fun title(value:String) = spaces.replace(value.trim(), " ").lowercase(Locale.ROOT)
    private fun station(value:String) = value.lowercase(Locale.ROOT).replace(Regex("[^a-z0-9]"), "")
    private val audited = setOf("italia1", "canale5", "rete4")
    private val explicitCountry = Regex("(?i)(?:^([a-z]{2}):|\\.([a-z]{2})$)")

    fun eligible(item:MediaEntry):Boolean {
        if(item.kind != MediaKind.LIVE || item.epgId.isBlank() || item.epgId.equals("null",true)) return false
        val clean = V2004EpgIdentity.clean(item.name)
        if(clean.country != null && clean.country != "IT") return false
        // Never strip a timeshift or infer a partial station name.
        if(station(clean.label) !in audited || clean.label.any{it=='+'}) return false
        if(explicitCountry.findAll(item.epgId).any{m ->
            m.groupValues.drop(1).any{it.isNotBlank() && !it.equals("it",true)}
        })return false
        return !V2004EpgIdentity.contradicts(item.name,item.categoryName,"IT",item.epgId)
    }

    fun current(events:List<EpgItem>,now:Long):EpgItem? {
        V163Epg.current(events,now)?.let{return it}
        val active=events.filter{it.start<=now && now<it.end && it.title.isNotBlank()}
        if(active.isEmpty() || active.map{title(it.title)}.distinct().size!=1)return null
        // Use one real provider row, never synthesize or extend a time window.
        return active.maxWithOrNull(compareBy<EpgItem>{it.start}.thenBy{it.end}.thenBy{it.description.length})
    }

    fun next(events:List<EpgItem>,now:Long):EpgItem? {
        val active=current(events,now)
        val candidates=if(active==null)events else events.filterNot{
            it.start<active.end && title(it.title)==title(active.title)
        }
        return V163Epg.next(candidates,now)
    }

    /** A valid raw display guide may replace a stale/future-only guide on ANY stream.
     * Do not turn two ambiguous windows into one trusted automation row. */
    fun merge(existing:Map<String,List<EpgItem>>,incoming:Map<String,List<EpgItem>>,now:Long):Map<String,List<EpgItem>> {
        var merged=V166EpgMerge.merge(existing,incoming,now)
        for((id,raw) in incoming){
            val previous=existing[id].orEmpty()
            if(current(merged[id].orEmpty(),now)==null){
                if(current(raw,now)!=null)merged=merged+(id to raw)
                else if(current(previous,now)!=null)merged=merged+(id to previous)
            }
        }
        return merged
    }

    /** Only callers with directly fetched data may supply provider; raw rows stay intact. */
    fun resolve(external:V1102Guide?,provider:List<EpgItem>,fallback:List<EpgItem>,now:Long):List<EpgItem> =
        if(current(provider,now)!=null)provider else V2004EpgDisplay.effective(external,fallback,now)
}
