package de.epimediahub.app.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.LooperMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],qualifiers="de-rDE-w640dp-h360dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2100CareUiTest {
    @get:Rule val compose=createComposeRule()
    @Test fun reportRequiresSeparateConfirmation() {
        var sent:String?=null
        compose.setContent { MaterialTheme {
            V2100CarePanel(true,true,Color.Cyan,{},submit={sent=it;"sent"},history={emptyList()})
        } }
        compose.onNodeWithTag("care-issue-picture_stutter").assertIsDisplayed().performClick()
        compose.runOnIdle{assertNull(sent)}
        compose.onNodeWithTag("care-confirm").performScrollTo().performClick()
        compose.onNodeWithTag("care-done").assertExists()
        compose.runOnIdle{assertEquals("picture_stutter",sent)}
    }
    @Test fun bannerOnlyShowsAvailableActions() {
        var switched=0
        var shown by mutableStateOf(true)
        compose.setContent { MaterialTheme {
            if(shown)V2100BannerActions({switched++},null,{},remember{FocusRequester()},false,true,false,Color.Cyan)
        } }
        compose.onNodeWithTag("care-stream-switch").assertIsDisplayed().performClick()
        compose.onNodeWithTag("care-report-live").assertDoesNotExist()
        compose.runOnIdle{assertEquals(1,switched);shown=false}
        compose.onNodeWithTag("care-stream-switch").assertDoesNotExist()
    }
}
