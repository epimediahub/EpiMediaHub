package de.epimediahub.app.data

import de.epimediahub.app.model.*
import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class V2000LibraryPerformanceTest {
    private fun reference(rows: List<MediaEntry>, limit: Int) = rows.asSequence()
        .filter { it.addedAt > 0L }.sortedByDescending { it.addedAt }
        .distinctBy { it.resumeKey }.take(limit.coerceAtLeast(0)).toList()
    @Test fun boundedSelectionMatchesLegacyOnRandomCatalogues() {
        val r=Random(87)
        repeat(80) {
            val rows=List(r.nextInt(0,1500)){ MediaEntry(r.nextInt(200).toString(),"film $it",
                MediaKind.MOVIE,addedAt=r.nextInt(-2,50).toLong(),sourceProfileId=(it%3).toString()) }
            val limit=r.nextInt(-2,350)
            assertEquals(reference(rows,limit),V158RecentlyAdded.select(rows,limit))
        }
    }
    @Test fun largeCatalogueAndBothUiLimits() {
        val r=Random(92)
        val rows=List(250_000){MediaEntry((it%150000).toString(),"Film $it",MediaKind.MOVIE,
            addedAt=r.nextInt(0,2000000).toLong())}
        for (limit in listOf(36,300)) assertEquals(reference(rows,limit),V158RecentlyAdded.select(rows,limit))
    }
    @Test fun duplicatesAndEqualTimestampKeepFirstProviderOrder() {
        val a=MediaEntry("a","first",MediaKind.MOVIE,addedAt=10)
        val b=a.copy(id="b",name="second")
        val c=a.copy(name="later duplicate")
        val d=a.copy(name="newer",addedAt=11)
        assertEquals(listOf(a,b),V158RecentlyAdded.select(listOf(a,b,c),2))
        assertEquals(listOf(d,b),V158RecentlyAdded.select(listOf(a,b,c,d),2))
        assertEquals(emptyList<MediaEntry>(),V158RecentlyAdded.select(listOf(a),0))
    }
}
