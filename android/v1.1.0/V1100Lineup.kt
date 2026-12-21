package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind

/** Immutable per-category index. Build it on Default once, never on a remote-key event. */
internal class V1100Lineup(entries: List<MediaEntry>, val profile: String) {
    class Station(val key: String, val name: String, val streams: List<MediaEntry>) {
        val first get() = streams.first()
    }
    private val byId = entries.asSequence().filter {
        it.kind == MediaKind.LIVE && it.id.isNotBlank() && it.name.isNotBlank() &&
            it.sourceProfileId.ifBlank { profile } == profile && !V191LiveHeaders.isNonPlayableName(it.name)
    }.distinctBy { it.id }.associateBy { it.id }
    val stations = V1100StationGrouping.groups(byId.values.map {
        V1100StationGrouping.Variant(profile, it.id, it.name)
    }).map { g -> Station(g.key, g.name, g.variants.map { byId.getValue(it.id) }) }
    val channels = stations.map { it.first }
    private val positions = buildMap {
        stations.forEachIndexed { index, station -> station.streams.forEach { put(it.id, index) } }
    }
    fun position(id: String): Int = positions[id] ?: -1
    fun step(id: String, direction: Int): Station? {
        val index = position(id)
        if (index < 0 || stations.size < 2) return null
        return stations[(index + direction + stations.size) % stations.size]
    }
}

/** Unique object per tune, including a return to the same physical stream. */
internal class V1100Route(
    val ticket: V1100TunePriority.Ticket,
    val lineup: V1100Lineup?,
    val station: V1100Lineup.Station?,
    val session: V1100StreamSession?,
    val attempt: V1100StreamSession.Attempt?
)
