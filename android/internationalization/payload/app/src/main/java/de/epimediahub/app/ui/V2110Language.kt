package de.epimediahub.app.ui

import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import de.epimediahub.app.R
import java.util.Locale

internal data class V2110LanguageOption(val code:String,val name:String,val flag:Int)
internal object V2110Language {
    val options=listOf(
        V2110LanguageOption("de","Deutsch",R.drawable.language_de),
        V2110LanguageOption("en","English",R.drawable.language_en),
        V2110LanguageOption("it","Italiano",R.drawable.language_it),
        V2110LanguageOption("tr","Türkçe",R.drawable.language_tr),
        V2110LanguageOption("pl","Polski",R.drawable.language_pl))
    private var initialized=false
    private var catalog=emptyMap<String,List<String>>()
    var selected by mutableStateOf<String?>(null)
        private set
    val current get()=selected ?: "de"
    val nativeName get()=options.first{it.code==current}.name
    fun initialize(context:Context,paired:Boolean) {
        if(initialized)return
        val prefs=context.getSharedPreferences("epi_ui_language",Context.MODE_PRIVATE)
        val rows=context.assets.open("epi_ui_translations.tsv").bufferedReader(Charsets.UTF_8).useLines{lines->
            lines.filter{it.isNotBlank() && !it.startsWith("#")}.map{line->
                val cols=line.split('\t').map{it.replace("\\n","\n")}
                require(cols.size==5 && cols.all{it.isNotBlank()}) {"Invalid language catalog row"}
                cols.first() to cols.drop(1)
            }.toList()
        }
        require(rows.map{it.first}.distinct().size==rows.size) {"Duplicate language key"}
        catalog=rows.toMap()
        selected=prefs.getString("code",null)?.takeIf{code->options.any{it.code==code}}
            ?:if(paired)"de" else null
        initialized=true
    }
    fun choose(context:Context,code:String):Boolean {
        if(options.none{it.code==code})return false
        if(!context.getSharedPreferences("epi_ui_language",Context.MODE_PRIVATE).edit().putString("code",code).commit())return false
        selected=code
        return true
    }
    fun text(source:String,code:String=current):String {
        val index=when(code){"en"->0;"it"->1;"tr"->2;"pl"->3;else->return source}
        return catalog[source]?.getOrNull(index) ?: source
    }
}
internal fun epiText(source:String)=V2110Language.text(source)

@Composable
internal fun V2110LanguagePicker(accent:Color,senior:Boolean,firstRun:Boolean,onDone:()->Unit) {
    val context=LocalContext.current
    val recommended=Locale.getDefault().language.takeIf{code->V2110Language.options.any{it.code==code}} ?: "en"
    var candidate by remember{mutableStateOf(V2110Language.selected?:recommended)}
    var failed by remember{mutableStateOf(false)}
    val focus=remember{FocusRequester()}
    BackHandler(enabled=firstRun) {}
    val body:@Composable ColumnScope.()->Unit={
        Image(painterResource(R.drawable.brand_header),contentDescription="EpiMediaHub",modifier=Modifier.width(220.dp).height(62.dp))
        V2000DialogTitle(V2110Language.text("Sprache auswählen",candidate),senior)
        V2000DialogBody(V2110Language.text("Wähle die Sprache für Menüs und Anleitungen. Du kannst sie später in den Einstellungen ändern.",candidate),senior)
        for(option in V2110Language.options) {
            val active=candidate==option.code
            Button(onClick={candidate=option.code;failed=false},
                modifier=Modifier.fillMaxWidth().heightIn(min=if(senior)56.dp else 44.dp)
                    .then(if(option.code==(V2110Language.selected?:recommended))Modifier.focusRequester(focus) else Modifier)
                    .v114FocusRing().testTag("language-"+option.code),
                shape=RoundedCornerShape(12.dp),
                colors=ButtonDefaults.buttonColors(containerColor=if(active)accent.copy(alpha=.28f)else Color(0xFF172331),contentColor=Color.White),
                border=BorderStroke(if(active)2.dp else 1.dp,if(active)accent else Color(0xFF526578)),
                contentPadding=PaddingValues(horizontal=16.dp,vertical=8.dp)) {
                Image(painterResource(option.flag),contentDescription=null,modifier=Modifier.size(42.dp,28.dp))
                Spacer(Modifier.width(14.dp))
                Text(option.name,fontSize=if(senior)22.sp else 18.sp,fontWeight=FontWeight.Bold,modifier=Modifier.weight(1f))
                if(active) Text("✓",fontSize=22.sp)
            }
        }
        if(failed)V2000DialogBody(V2110Language.text("Sprache konnte nicht gespeichert werden. Bitte erneut versuchen.",candidate),senior)
        V2000DialogAction(V2110Language.text("Weiter",candidate),senior,accent,true,Modifier.fillMaxWidth().testTag("language-confirm")){
            if(V2110Language.choose(context,candidate))onDone() else failed=true
        }
        if(!firstRun)V2000DialogAction(epiText("Abbrechen"),senior,accent,false,Modifier.fillMaxWidth(),onDone)
        LaunchedEffect(Unit){withFrameNanos{};runCatching{focus.requestFocus()}}
    }
    if(firstRun) {
        Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center) {
            Surface(Modifier.fillMaxWidth(.94f).widthIn(max=700.dp).padding(10.dp),shape=RoundedCornerShape(18.dp),
                color=if(senior)V1100Bg else Color(0xFF0A0F17),border=BorderStroke(1.dp,accent),contentColor=Color.White) {
                Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(18.dp),verticalArrangement=Arrangement.spacedBy(8.dp),content=body)
            }
        }
    } else V2000DialogFrame(senior,accent,"language-picker","EpiMediaHub",onDone,body)
}
