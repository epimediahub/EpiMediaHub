package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test
class V2006GuideContentTest {
    @Test fun allFeaturesHaveSeparateVisualPracticeChapters(){
        val all=V2006GuideContent.lessons
        assertEquals(V2006GuideId.values().toSet(),all.map{it.id}.toSet())
        assertEquals(12,all.size)
        assertTrue(all.all{it.steps.size==2 && it.title.isNotBlank() && it.description.isNotBlank() && it.practice.isNotBlank() && it.phases>=2})
    }
    @Test fun firstStartAndManualGuideShowAllWhileUpdateIsShorter(){
        assertEquals(12,V2006GuideContent.chapters(true,2004).size)
        assertEquals(12,V2006GuideContent.chapters(false,0).size)
        val update=V2006GuideContent.chapters(false,2004)
        assertEquals(4,update.size)
        assertTrue(update.any{it.id==V2006GuideId.EPG})
        assertTrue(update.any{it.id==V2006GuideId.STREAM})
    }
    @Test fun everyPracticeCyclesAndCanReset(){
        V2006GuideContent.lessons.forEach{lesson->
            var phase=0;repeat(lesson.phases){phase=V2006GuideContent.nextPhase(lesson,phase)}
            assertEquals(0,phase)
            assertTrue(V2006GuideContent.nextPhase(lesson,-1) in 0 until lesson.phases)
            assertTrue(V2006GuideContent.nextPhase(lesson,99) in 0 until lesson.phases)
        }
    }
    @Test fun navigationNeverRunsPastEitherBoundary(){
        assertNull(V2006GuideContent.previousPage(0));assertEquals(0,V2006GuideContent.previousPage(1))
        assertEquals(1,V2006GuideContent.nextPage(0,12));assertNull(V2006GuideContent.nextPage(11,12))
    }
}
