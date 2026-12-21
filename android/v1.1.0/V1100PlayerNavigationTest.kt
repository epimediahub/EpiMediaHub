package de.epimediahub.app.ui

import android.content.Context
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.Screen
import de.epimediahub.app.data.PrefsRepository
import de.epimediahub.app.data.V128ParentalControl
import de.epimediahub.app.model.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.LooperMode
import org.robolectric.shadows.ShadowLooper

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28])
@LooperMode(LooperMode.Mode.PAUSED)
class V1100PlayerNavigationTest {
    private fun vm(parental: Boolean = false): MainViewModel {
        val app = RuntimeEnvironment.getApplication()
        for (name in listOf("epi_parental_v128", "epimediahub", "epimedia_simple_mode"))
            app.getSharedPreferences(name, Context.MODE_PRIVATE).edit().clear().commit()
        V1100SimplePreferences.setEnabled(app, true)
        if (parental) {
            val guard = V128ParentalControl(app)
            guard.setPin("3141")
            guard.update(true, false, false)
        }
        PrefsRepository(app).savePlaylists(listOf(PlaylistProfile("de", "DE", "", PlaylistType.M3U)))
        return MainViewModel(app)
    }

    private fun channel(id: String, name: String) =
        MediaEntry(id, name, MediaKind.LIVE, sourceProfileId = "de")

    @Test fun queuedFallbackLosesToARapidPairOfChannelKeys() {
        val model = vm()
        val book = V1100Lineup(listOf(channel("1", "Das Erste HD"), channel("2", "Das Erste SD"),
            channel("3", "ZDF HD"), channel("4", "RTL HD")), "de")
        model.v1100Open(book, book.stations.first())
        ShadowLooper.idleMainLooper()
        val original = (model.ui.value.screen as Screen.Player).item
        val route = model.v1100Route!!
        val session = route.session!!
        val attempt = route.attempt!!
        assertTrue(session.beginAfterRelease(attempt, 0))
        val next = session.error(attempt.token)!!.next!!
        assertEquals("2", next.variant)
        assertTrue(model.v1100Failover(route, next))
        model.v1100Step(original, book.channels, 1)
        model.v1100Step(original, book.channels, 1)
        ShadowLooper.idleMainLooper()
        assertEquals("4", (model.ui.value.screen as Screen.Player).item.id)
        assertFalse(model.v1100Current(route))
        assertFalse(model.v1100Failover(route, next))
        model.back()
        assertEquals(Screen.Home, model.ui.value.screen)
    }

    @Test fun restrictedSeniorStationAsksForPinAndCancellationKeepsHome() {
        val model = vm(parental = true)
        val book = V1100Lineup(listOf(channel("1", "Sender HD").copy(adult = true),
            channel("2", "Sender SD").copy(adult = true)), "de")
        model.v1100Open(book, book.stations.single())
        assertNotNull(model.ui.value.pinPrompt)
        model.cancelParentalPin()
        ShadowLooper.idleMainLooper()
        assertNull(model.v1100Route)
        assertEquals(Screen.Home, model.ui.value.screen)
    }
}
