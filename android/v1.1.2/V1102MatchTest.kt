package de.epimediahub.app.ui
import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
class V1102MatchTest {
    @Test fun exactFilmOnly()=runBlocking{
        val a=MediaEntry("1","Fast & Furious (2009)",MediaKind.MOVIE,year="2009")
        val b=MediaEntry("2","Fast & Furious 5",MediaKind.MOVIE)
        assertEquals(a,V1102Match.unique(sequenceOf(a,b),V1102Match.title("Fast & Furious"),MediaKind.MOVIE,"2009"))
        assertNull(V1102Match.unique(sequenceOf(a,a.copy(id="3")),V1102Match.title("Fast & Furious"),MediaKind.MOVIE))
        assertNull(V1102Match.unique(sequenceOf(a),V1102Match.title("Harry Potter"),MediaKind.MOVIE))
    }
    @Test fun explicitEpisodeOnly(){
        assertEquals(2 to 7,V1102Match.episodeNumbers(EpgItem("Serie S02E07","",100,200)))
        assertNull(V1102Match.episodeNumbers(EpgItem("Serie","",100,200)))
        assertNull(V1102Match.episodeNumbers(EpgItem("Serie S02E07","S02E08",100,200)))
    }
    @Test fun mediaLibraryRejectsWrongDayOrExcerpt(){
        val e=EpgItem("WWE NXT","",10000,13600)
        val m=MediaEntry("1","WWE NXT",MediaKind.MOVIE)
        assertTrue(V1102Match.publicMatch(e,m,10000,3600))
        assertFalse(V1102Match.publicMatch(e,m,10000,120))
        assertFalse(V1102Match.publicMatch(e,m,10000-86400,3600))
    }
}
