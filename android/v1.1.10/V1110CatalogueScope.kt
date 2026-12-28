package de.epimediahub.app.ui

import de.epimediahub.app.model.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

internal object V1110CatalogueScope {
    /** Prefer the active configured profile; include every other Xtream catalogue once. */
    fun ordered(profiles:List<PlaylistProfile>,active:PlaylistProfile?):List<PlaylistProfile>{
        val current=profiles.firstOrNull{it.id==active?.id}
        return (listOfNotNull(current)+profiles.filter{it.type==PlaylistType.XTREAM})
            .distinctBy{it.id}
    }
}
internal object V1110CacheStatus {
    private val mutable=MutableStateFlow<Map<Pair<String,MediaKind>,String>>(emptyMap())
    val rows:StateFlow<Map<Pair<String,MediaKind>,String>> = mutable
    @Synchronized fun retain(ids:Set<String>){
        mutable.value=mutable.value.filterKeys{it.first in ids}
    }
    @Synchronized fun set(p:PlaylistProfile,kind:MediaKind,status:String){
        val label=if(kind==MediaKind.MOVIE)"Filme" else "Serien"
        mutable.value=mutable.value+( (p.id to kind) to (p.name.take(100)+" · "+label+": "+status) )
    }
}
