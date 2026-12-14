package de.epimediahub.app.ui

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.LooperMode

@OptIn(ExperimentalTestApi::class, ExperimentalComposeUiApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28], qualifiers = "w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V1100IntegrationTest {
    @get:Rule val compose = createComposeRule()

    @Test fun seniorHomeHasRemoteTargetsAndEnterOpensLiveTv() {
        var opened = ""
        compose.setContent {
            val mode = LocalInputModeManager.current
            SideEffect { mode.requestInputMode(InputMode.Keyboard) }
            MaterialTheme {
                V1100SimpleHome({ opened = "live" }, { opened = "movies" }, { opened = "series" },
                    { opened = "favorites" }, { opened = "history" }, { opened = "settings" })
            }
        }
        listOf("Live-TV", "Filme", "Serien", "Favoriten", "Einstellungen", "Zuletzt angesehen").forEach {
            compose.onNodeWithText(it).assertIsDisplayed().assertHasClickAction()
        }
        val tile = compose.onNodeWithText("Live-TV")
        tile.performSemanticsAction(SemanticsActions.RequestFocus) { it() }
        tile.performKeyInput { keyDown(Key.Enter); keyUp(Key.Enter) }
        compose.runOnIdle { assertEquals("live", opened) }
    }

    @Test fun sportDialogForwardsChannelKeysWithoutChoosingAnAnswer() {
        var answers = 0
        var direction = 0
        compose.setContent {
            val mode = LocalInputModeManager.current
            SideEffect { mode.requestInputMode(InputMode.Keyboard) }
            MaterialTheme {
                V187SportModeOffer({ answers++ }, { answers++ }, onZap = { direction = it })
            }
        }
        compose.mainClock.advanceTimeBy(250L)
        val button = compose.onNodeWithTag("sportmode-decline")
        button.performSemanticsAction(SemanticsActions.RequestFocus) { it() }
        button.performKeyInput { keyDown(Key.DirectionUp); keyUp(Key.DirectionUp) }
        compose.runOnIdle { assertEquals(1, direction); assertEquals(0, answers) }
    }

    @Test fun smartStreamCanBeOptedInOrOutIndependentOfSeniorSkin() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val store = V1100SimplePreferences
        ctx.getSharedPreferences("epimedia_simple_mode", Context.MODE_PRIVATE).edit().clear().commit()
        assertFalse(store.enabled(ctx))
        assertFalse(store.smartEnabled(ctx))
        store.setSmartEnabled(ctx, true)
        assertTrue(store.smartEnabled(ctx))
        assertFalse(store.enabled(ctx))
        store.setEnabled(ctx, true)
        assertTrue(store.smartEnabled(ctx))
        store.setSmartEnabled(ctx, false)
        assertTrue(store.enabled(ctx))
        assertFalse(store.smartEnabled(ctx))
        store.setEnabled(ctx, false)
        assertFalse(store.smartEnabled(ctx))
    }

    @Test fun onDemandExplicitChoiceSurvivesSkinChanges() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val store = V1100SimplePreferences
        ctx.getSharedPreferences("epimedia_simple_mode", Context.MODE_PRIVATE).edit().clear().commit()
        val prefs = ctx.getSharedPreferences("epimedia_smart_v1102", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()
        try {
            assertFalse(store.enabled(ctx))
            assertTrue(V1102Options.enabled(ctx, "ondemand"))
            V1102Options.set(ctx, "ondemand", false)
            store.setEnabled(ctx, true)
            assertFalse(V1102Options.enabled(ctx, "ondemand"))
            V1102Options.set(ctx, "ondemand", true)
            store.setEnabled(ctx, false)
            assertTrue(V1102Options.enabled(ctx, "ondemand"))
        } finally {
            prefs.edit().clear().commit()
            store.setEnabled(ctx, false)
        }
    }

    @Test fun pairedModeReportsActualPreferenceAndRejectsLateOrUnpairedUpdates() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val store = V1100SimplePreferences
        val pairing = ctx.getSharedPreferences("epimediahub_provisioning", Context.MODE_PRIVATE)
        pairing.edit().putString("provisioning_payload", JSONObject().put("session_token","paired").toString()).commit()
        val remote = JSONObject().put("policy", "on").put("revision", 2L)
        store.resetRemote(ctx)
        store.setEnabled(ctx, false)
        assertNull(store.sync(ctx, "another", remote))
        assertFalse(store.enabled(ctx))
        assertTrue(store.sync(ctx, "paired", remote)!!.getBoolean("enabled"))
        store.setEnabled(ctx, false)
        assertTrue(store.enabled(ctx))
        remote.put("policy", "off").put("revision", 1L)
        assertEquals(2L, store.sync(ctx, "paired", remote)!!.getLong("revision"))
        assertTrue(store.enabled(ctx))
        remote.put("policy", "local").put("revision", 3L)
        assertFalse(store.sync(ctx, "paired", remote)!!.getBoolean("enabled"))
        store.setEnabled(ctx, true)
        assertTrue(store.sync(ctx, "paired", remote)!!.getBoolean("enabled"))
    }
}
