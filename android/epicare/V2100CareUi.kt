@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import de.epimediahub.app.data.V2100CareClient
import de.epimediahub.app.data.V2100CareProtocol
import de.epimediahub.app.data.V2100CareQueue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.Locale

internal data class V2100CareActions(val report: (() -> Unit)? = null, val manualStream: Boolean = false)
internal val LocalV2100Care = staticCompositionLocalOf { V2100CareActions() }

internal fun v2100Text(de: String, it: String, en: String): String = when (Locale.getDefault().language) {
    "de" -> de; "it" -> it; else -> en
}
internal fun v2100HelpLabel() = v2100Text("Hilfe","Aiuto","Help")
internal fun v2100ReportLabel() = v2100Text("Problem melden","Segnala problema","Report a problem")
internal fun v2100IssueLabel(issue: String): String = when(issue) {
    "picture_stutter" -> v2100Text("Bild ruckelt","Immagine a scatti","Picture stutters")
    "no_picture" -> v2100Text("Kein Bild","Nessuna immagine","No picture")
    "no_audio" -> v2100Text("Kein Ton","Nessun audio","No sound")
    "av_sync" -> v2100Text("Bild und Ton versetzt","Audio fuori sincrono","Audio out of sync")
    "live_unavailable" -> v2100Text("Sender geht nicht","Canale non disponibile","Channel unavailable")
    "epg_wrong" -> v2100Text("TV-Programm falsch","Guida TV errata","Wrong TV guide")
    "vod_unavailable" -> v2100Text("Film / Serie startet nicht","Film / serie non parte","Movie / series won't start")
    "subtitle" -> v2100Text("Untertitel fehlen","Sottotitoli mancanti","Subtitles missing")
    "vpn" -> "VPN"
    "app_error" -> v2100Text("App hängt oder stürzt ab","App bloccata o in crash","App freezes or crashes")
    else -> v2100Text("Anderes Problem","Altro problema","Other problem")
}
private fun v2100Status(value: String) = when(value) {
    "open" -> v2100Text("Eingegangen","Ricevuto","Received")
    "working" -> v2100Text("In Bearbeitung","In lavorazione","In progress")
    "resolved" -> v2100Text("Gelöst","Risolto","Resolved")
    else -> v2100Text("Ausstehend","In attesa","Pending")
}

@Composable
internal fun V2100CareHost(active: Boolean, allowed: Boolean, isTv: Boolean, senior: Boolean,
    playback: Boolean, accent: Color, content: @Composable () -> Unit) {
    val context = LocalContext.current
    val client = remember(context,isTv) { V2100CareClient(context,isTv) }
    val queue = remember(context) { V2100CareQueue(context) }
    var token by remember(client) { mutableStateOf(client.token) }
    var support by remember { mutableStateOf(false) }
    var manualStream by remember { mutableStateOf(false) }
    var opened by remember { mutableStateOf(false) }
    var leaseUntil by remember { mutableLongStateOf(0L) }
    LaunchedEffect(leaseUntil) {
        if(leaseUntil>0) delay((leaseUntil-android.os.SystemClock.elapsedRealtime()).coerceAtLeast(0))
        support=false;manualStream=false
    }
    LaunchedEffect(client,active) {
        support = false; manualStream = false
        if (!active || !client.configured) {
            if (client.token == null) withContext(Dispatchers.IO) { queue.clear() }
            return@LaunchedEffect
        }
        while (true) {
            val current = client.token
            if (current != token) { opened = false; support = false; manualStream = false; token = current }
            if (current == null) {
                withContext(Dispatchers.IO) { queue.clear() }
                delay(1000)
                continue
            }
            val lease = client.snapshot(current)
            val snapshot = lease?.payload as? JSONObject
            if (client.token == current) {
                leaseUntil=if(lease!=null) android.os.SystemClock.elapsedRealtime() +
                    ((lease.expires-System.currentTimeMillis()/1000).coerceIn(0,30)*1000) else 0
                support = snapshot?.optJSONObject("flags")?.optBoolean("support") == true
                manualStream = snapshot?.optJSONObject("flags")?.optBoolean("manual_stream") == true
                // Submit only reports previously confirmed by this exact paired device.
                if (support) {
                    val pending = withContext(Dispatchers.IO) { queue.pending(current,System.currentTimeMillis()/1000) }
                    // Bound work per cycle, never compete with zapping on the main thread.
                    for (report in pending.take(2)) {
                        if (client.token != current || System.currentTimeMillis()/1000 >= lease!!.expires) break
                        val result = client.request(current,"report",report)
                        val id = report.optString("id")
                        if (result != null && result.optString("id") == id && result.optString("status") in setOf("open","working","resolved")) {
                            withContext(Dispatchers.IO) { queue.delivered(current,System.currentTimeMillis()/1000,id) }
                        }
                    }
                }
            } else { support = false; manualStream = false; opened = false }
            delay(if (snapshot != null) 15000 else 10000)
        }
    }
    LaunchedEffect(allowed,active,token) { if (!allowed || !active || token == null) opened = false }
    val reportAction: (() -> Unit)? = if (active && allowed && support && token != null) {
        { if (client.token == token && android.os.SystemClock.elapsedRealtime()<leaseUntil) opened = true }
    } else null
    CompositionLocalProvider(LocalV2100Care provides V2100CareActions(reportAction, active && allowed && manualStream)) {
        content()
        if (opened && allowed && active && token != null) {
            val owner = token!!
            V2100CarePanel(isTv,senior,accent,onClose={opened=false},
                submit={ issue ->
                    if (client.token != owner) return@V2100CarePanel "failed"
                    val report = client.newReport(issue,playback)
                    val saved = withContext(Dispatchers.IO) { queue.add(owner,System.currentTimeMillis()/1000,report) }
                    if (!saved) "failed" else {
                        val response = if (support) client.request(owner,"report",report) else null
                        val id=report.optString("id")
                        if (response != null && response.optString("id") == id && response.optString("status") in setOf("open","working","resolved")) {
                            withContext(Dispatchers.IO) { queue.delivered(owner,System.currentTimeMillis()/1000,id) }
                            "sent"
                        } else "queued"
                    }
                },
                history={
                    val result=client.request(owner,"reports")?.optJSONArray("reports")
                    if(result==null) null else (0 until minOf(result.length(),30)).mapNotNull { i ->
                        result.optJSONObject(i)?.let { obj ->
                            val issue=obj.optString("issue"); val status=obj.optString("status")
                            if(issue in V2100CareProtocol.issues && status in setOf("open","working","resolved")) issue to status else null
                        }
                    }
                })
        }
    }
}

@Composable
internal fun V2100CarePanel(isTv:Boolean, senior:Boolean, accent:Color, onClose:()->Unit,
    submit:suspend (String)->String, history:suspend ()->List<Pair<String,String>>?) {
    val scope=rememberCoroutineScope()
    var selected by remember { mutableStateOf<String?>(null) }
    var stage by remember { mutableStateOf("select") }
    var records by remember { mutableStateOf<List<Pair<String,String>>?>(null) }
    val first=remember(stage){FocusRequester()}
    Dialog(onDismissRequest={if(stage!="sending") onClose()},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        val input=LocalInputModeManager.current
        Surface(Modifier.fillMaxWidth(if(isTv) .8f else .94f).widthIn(max=700.dp)
            .fillMaxHeight(if(isTv) .86f else .90f).testTag("epicare-panel"),
            shape=MaterialTheme.shapes.large,color=MaterialTheme.colorScheme.surface,
            border=androidx.compose.foundation.BorderStroke(2.dp,accent)) {
            Column(Modifier.fillMaxSize().padding(if(isTv) 20.dp else 14.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                Text("EpiCare · "+v2100HelpLabel(),fontSize=if(senior) 27.sp else 22.sp,color=accent)
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),
                    verticalArrangement=Arrangement.spacedBy(6.dp)) {
                    @Composable fun action(label:String,modifier:Modifier=Modifier,enabled:Boolean=true,click:()->Unit) {
                        Button(onClick=click,enabled=enabled,modifier=modifier.fillMaxWidth().heightIn(min=if(senior) 56.dp else 46.dp).v114FocusRing(),
                            colors=ButtonDefaults.buttonColors(containerColor=MaterialTheme.colorScheme.primaryContainer,
                                contentColor=MaterialTheme.colorScheme.onPrimaryContainer)) {
                            Text(label,fontSize=if(senior) 20.sp else 16.sp)
                        }
                    }
                    when(stage) {
                        "select" -> {
                            Text(v2100Text("Was funktioniert nicht?","Cosa non funziona?","What isn't working?"),fontSize=18.sp)
                            val list=if(senior) listOf("picture_stutter","no_picture","no_audio","live_unavailable","vod_unavailable","other") else V2100CareProtocol.issues
                            list.forEachIndexed { index,issue -> action(v2100IssueLabel(issue),(if(index==0) Modifier.focusRequester(first) else Modifier).testTag("care-issue-"+issue)) { selected=issue; stage="confirm" } }
                            action(v2100Text("Meine Meldungen","Le mie segnalazioni","My reports")) {
                                stage="loading"; scope.launch { records=history(); stage="history" }
                            }
                        }
                        "confirm" -> {
                            Text(v2100IssueLabel(selected ?: "other"),fontSize=22.sp)
                            Text(v2100Text("Fehlerart, App-Version, Gerätetyp, Netzwerkart und freier Speicher werden an den Support gesendet. Keine Zugangsdaten, Sender- oder Filmtitel.",
                                "Invieremo tipo di errore, versione, tipo di dispositivo, rete e spazio libero. Nessuna credenziale o titolo.",
                                "The issue, app version, device type, network type and free space will be sent to support. No credentials or media titles."))
                            action(v2100Text("Meldung senden","Invia segnalazione","Send report"),Modifier.focusRequester(first).testTag("care-confirm")) {
                                val issue=selected ?: return@action
                                stage="sending"; scope.launch { stage=submit(issue) }
                            }
                            action(v2100Text("Zurück","Indietro","Back")) { stage="select" }
                        }
                        "sending","loading" -> Text(v2100Text("Bitte warten …","Attendi …","Please wait …"))
                        "sent","queued","failed" -> {
                            Text(when(stage) {
                                "sent" -> v2100Text("Danke! Deine Meldung ist eingegangen.","Grazie! Segnalazione ricevuta.","Thank you! Your report was received.")
                                "queued" -> v2100Text("Meldung gespeichert. Sie wird bei aktiver Verbindung erneut gesendet.","Segnalazione salvata. Verrà inviata alla prossima connessione.","Report saved. It will be retried when connected.")
                                else -> v2100Text("Meldung konnte nicht gespeichert werden. Bitte später erneut versuchen.","Impossibile salvare la segnalazione. Riprova più tardi.","Could not save your report. Please try again later.")
                            },fontSize=20.sp)
                            action(v2100Text("Fertig","Fine","Done"),Modifier.focusRequester(first).testTag("care-done"),click=onClose)
                        }
                        "history" -> {
                            val entries=records
                            if(entries==null) Text(v2100Text("Status gerade nicht verfügbar.","Stato non disponibile.","Status unavailable."))
                            else if(entries.isEmpty()) Text(v2100Text("Noch keine Meldungen.","Nessuna segnalazione.","No reports yet."))
                            else entries.forEach { (issue,status) -> Text(v2100IssueLabel(issue)+" · "+v2100Status(status),fontSize=18.sp) }
                            action(v2100Text("Zurück","Indietro","Back"),Modifier.focusRequester(first)) { stage="select" }
                        }
                    }
                }
                if(stage!="sending") TextButton(onClick=onClose,modifier=Modifier.v114FocusRing()) { Text(v2100Text("Schließen","Chiudi","Close")) }
            }
        }
        LaunchedEffect(stage) { if(isTv && stage !in setOf("sending","loading")) { input.requestInputMode(InputMode.Keyboard); withFrameNanos{}; runCatching { first.requestFocus() } } }
    }
}
