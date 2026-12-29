package de.epimediahub.app.ui

import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import de.epimediahub.app.R
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.LooperMode
import java.io.File

/** Native render of real production tile composables, not a reconstruction of home or a live account. */
@OptIn(ExperimentalComposeUiApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],qualifiers="de-rDE-w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2201HomeTileUiTest {
    @get:Rule val compose=createAndroidComposeRule<ComponentActivity>()
    private val titles=listOf("LIVE TV","FILME","SERIEN","MEDIATHEK","SMARTTUBE","RADIO")
    private val subtitles=listOf("Sender · EPG · schneller Wechsel","Kategorien · Details · Resume","Staffeln · Episoden · Resume","Sender · Sendungen · Details","YouTube · integriert · TV optimiert","Sender weltweit · Favoriten · Suche")
    private val icons=listOf(R.drawable.icon_live,R.drawable.icon_movies,R.drawable.icon_series,R.drawable.epi_mediathek_v2106,R.drawable.icon_playlist,R.drawable.icon_radio_v149)

    private fun save(name:String) {
        val activity=compose.activity
        val bitmap=compose.runOnIdle { captureV2200Content(activity) }
        val dir=File(System.getenv("EPI_PREMIUM_SCREENSHOTS")?:"build/outputs/premium-qa")
        check(dir.exists()||dir.mkdirs())
        File(dir,"home-$name-native.png").outputStream().use{assertTrue(bitmap.compress(Bitmap.CompressFormat.PNG,100,it))}
    }

    private fun render(skinId:String, realisticHeight:Boolean=false, senior:Boolean=false){
        val skin=checkNotNull(V2150StandardSkins.get(skinId))
        var clicked=0
        compose.setContent {
            val input=LocalInputModeManager.current
            SideEffect { input.requestInputMode(InputMode.Keyboard) }
            MaterialTheme {
                CompositionLocalProvider(LocalV2150StandardSkin provides skin) {
                    BoxWithConstraints(Modifier.fillMaxSize().v2200PremiumBackdrop(skin).testTag("home-test")) {
                        val headerHeight=if(realisticHeight)maxHeight*.36f else 48.dp
                        Column(Modifier.fillMaxSize()) {
                            Row(Modifier.fillMaxWidth().height(headerHeight).padding(horizontal=52.dp),verticalAlignment=Alignment.CenterVertically){
                                Image(painterResource(R.drawable.brand_header),"EpiMediaHub",Modifier.width(180.dp).height(42.dp),contentScale=ContentScale.Fit)
                                Spacer(Modifier.width(18.dp))
                                Text(skin.label,color=Color.White,fontSize=20.sp,fontWeight=FontWeight.Bold)
                            }
                            if(realisticHeight)Spacer(Modifier.height(36.dp))
                            Column(Modifier.weight(1f).fillMaxWidth().padding(start=if(realisticHeight)80.dp else 52.dp,end=if(realisticHeight)80.dp else 52.dp,top=if(realisticHeight)14.dp else 12.dp,bottom=if(realisticHeight)30.dp else 18.dp),verticalArrangement=Arrangement.spacedBy(13.dp)) {
                                if(!senior) {
                                    repeat(3){ row ->
                                        Row(Modifier.fillMaxWidth().weight(1f),horizontalArrangement=Arrangement.spacedBy(13.dp)){
                                            repeat(2){ col ->
                                                val i=row*2+col
                                                V083TileCard(titles[i],subtitles[i],icons[i],skin.accent,true,false,
                                                    Modifier.weight(1f).fillMaxHeight().testTag("home-$i"),{clicked++})
                                            }
                                        }
                                    }
                                } else {
                                    Row(Modifier.fillMaxWidth().weight(1f),horizontalArrangement=Arrangement.spacedBy(11.dp)){
                                        V1103HomeTile("Live-TV","Fernsehen",Modifier.weight(1f).fillMaxHeight().testTag("home-0"),R.drawable.icon_live,active=true,onClick={clicked++})
                                        V1103HomeTile("Filme","Videothek",Modifier.weight(1f).fillMaxHeight().testTag("home-1"),R.drawable.icon_movies,onClick={clicked++})
                                    }
                                    Row(Modifier.fillMaxWidth().weight(1f),horizontalArrangement=Arrangement.spacedBy(11.dp)){
                                        V1103HomeTile("Serien","Alle Folgen",Modifier.weight(1f).fillMaxHeight().testTag("home-2"),R.drawable.icon_series,onClick={clicked++})
                                        V1103HomeTile("Favoriten","Meine Sender",Modifier.weight(1f).fillMaxHeight().testTag("home-3"),glyph="★",onClick={clicked++})
                                    }
                                    V1103HomeTile("Zuletzt angesehen","",Modifier.fillMaxWidth().height(52.dp).testTag("home-4"),glyph="↺",onClick={clicked++})
                                }
                            }
                        }
                    }
                }
            }
        }
        compose.waitForIdle()
        for(i in 0 until (if(senior)5 else 6))compose.onNodeWithTag("home-$i").assertIsDisplayed()
        // Settle the original home tile's delayed focus restoration before asking its actual clickable node for focus.
        compose.mainClock.advanceTimeBy(300L)
        compose.waitForIdle()
        val target=compose.onNodeWithTag("home-1")
        target.performSemanticsAction(SemanticsActions.RequestFocus)
        compose.mainClock.advanceTimeBy(200L)
        compose.waitForIdle()
        target.assertIsFocused()
        if(!senior) target.assert(SemanticsMatcher.expectValue(V114FocusVisible,true))
        save(skinId+(if(senior)"-senior" else if(realisticHeight)"-tv-height" else "-standard"))
        compose.onNodeWithTag("home-1").performClick()
        compose.runOnIdle { assertEquals(1,clicked) }
    }
    @Test fun blue()=render("epi_blue")
    @Test fun midnight()=render("midnight")
    @Test fun aurora()=render("aurora")
    @Test fun gold()=render("royal_gold")
    @Test fun glass()=render("epi_glass")
    @Test fun light()=render("epi_light")
    @Test fun tvHeight()=render("epi_blue",realisticHeight=true)
    @Test fun senior()=render("epi_glass",senior=true)
}
