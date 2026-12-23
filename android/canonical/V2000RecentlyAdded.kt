package de.epimediahub.app.data

import de.epimediahub.app.model.MediaEntry
import java.util.TreeSet

/** Keep only the best [limit] unique dated entries. Stable provider order breaks ties. */
internal object V158RecentlyAdded {
    private data class Ranked(val entry: MediaEntry, val order: Int)
    private val ranking = compareByDescending<Ranked> { it.entry.addedAt }.thenBy { it.order }

    fun select(all: List<MediaEntry>, limit: Int = 36): List<MediaEntry> {
        if (limit <= 0) return emptyList()
        val best = TreeSet(ranking)
        val retained = HashMap<String, Ranked>()
        all.forEachIndexed { order, entry ->
            if (entry.addedAt <= 0L) return@forEachIndexed
            val key = entry.resumeKey
            val candidate = Ranked(entry, order)
            val previous = retained[key]
            if (previous != null) {
                if (ranking.compare(candidate, previous) >= 0) return@forEachIndexed
                best.remove(previous)
            } else if (best.size >= limit) {
                val worst = best.last()
                if (ranking.compare(candidate, worst) >= 0) return@forEachIndexed
                best.remove(worst)
                retained.remove(worst.entry.resumeKey)
            }
            best.add(candidate)
            retained[key] = candidate
        }
        return best.map { it.entry }
    }
}
