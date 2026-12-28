"""Apply to the verified canonical 2.0.3 project; fail if integration anchors drift."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
def replace(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError(f"Expected exactly one integration anchor: {old[:120]!r}")
    return s.replace(old,new,1)

def apply(root):
    main=root/"app/src/main/java/de/epimediahub/app"
    test=root/"app/src/test/java/de/epimediahub/app/data"
    app=main/"EpiMediaHubApp.kt"
    radio=main/"radio/RadioPlayback.kt"
    s=app.read_text()
    r=radio.read_text()
    r=replace(r, "        fun pauseForVideo() { active?.session?.player?.pause() }",
        "        fun pauseForVideo() { active?.session?.player?.pause() }\n        fun activeForManagedUpdate(): Boolean = active?.session?.player?.playWhenReady == true")
    s=replace(s,"import de.epimediahub.app.data.AppUpdateManager\n",
        "import de.epimediahub.app.data.AppUpdateManager\nimport de.epimediahub.app.data.ManagedUpdateClient\nimport de.epimediahub.app.data.ManagedUpdateGrant\nimport de.epimediahub.app.data.ManagedUpdatePolicy\nimport android.os.SystemClock\nimport androidx.compose.ui.window.DialogProperties\nimport kotlinx.coroutines.CancellationException\n")
    s=replace(s,"    var updateInfo by remember { mutableStateOf<AppUpdateInfo?>(null) }",
        """    var updateInfo by remember { mutableStateOf<AppUpdateInfo?>(null) }
    var managedGrant by remember { mutableStateOf<ManagedUpdateGrant?>(null) }
    var requiredSuppressed by remember { mutableStateOf(false) }
    var dismissedGeneration by remember { mutableStateOf("") }
    var radioBusy by remember { mutableStateOf(false) }
    var leaseClock by remember { mutableStateOf(SystemClock.elapsedRealtime()) }
    LaunchedEffect(Unit) {
        while (true) {
            leaseClock = SystemClock.elapsedRealtime()
            radioBusy = de.epimediahub.app.radio.RadioPlaybackService.activeForManagedUpdate()
            delay(1_000L)
        }
    }""")
    s=replace(s,"""    LaunchedEffect(Unit) {
        AppUpdateManager.schedule(context.applicationContext)
        updateInfo = runCatching {
            AppUpdateManager.checkIfDue(context.applicationContext)
        }.getOrNull()
    }""",
        """    LaunchedEffect(Unit) {
        AppUpdateManager.schedule(context.applicationContext)
    }
    // A campaign is fetched when the app enters the foreground, never from a
    // playback worker. While offered, renew its short lease so Not-Aus works.
    LaunchedEffect(foreground, dashboardPaired) {
        managedGrant = null
        if (!foreground || !dashboardPaired) return@LaunchedEffect
        val appContext = context.applicationContext
        val first = ManagedUpdateClient.fetch(appContext)
        val available = try {
            if (first != null) AppUpdateManager.checkNow(appContext)
            else AppUpdateManager.checkIfDue(appContext)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) { null }
        if (first == null) {
            if (updateInfo == null && dismissedGeneration != "ordinary") updateInfo = available
            return@LaunchedEffect
        }
        if (available != null &&
            first.valid(SystemClock.elapsedRealtime(), BuildConfig.VERSION_CODE, available.versionCode)) {
            // Revalidate after the potentially slow manifest request.
            val fresh = ManagedUpdateClient.fetch(appContext)
            if (fresh != null && fresh.generation == first.generation &&
                fresh.valid(SystemClock.elapsedRealtime(),BuildConfig.VERSION_CODE,available.versionCode) &&
                dismissedGeneration != fresh.generation) {
                managedGrant = fresh
                updateInfo = available
                while (true) {
                    delay(20_000L)
                    val current = ManagedUpdateClient.fetch(appContext)
                    if (current == null || current.generation != fresh.generation ||
                        !current.valid(SystemClock.elapsedRealtime(),BuildConfig.VERSION_CODE,available.versionCode)) {
                        managedGrant = null
                        break
                    }
                    managedGrant = current
                }
            } else if (dismissedGeneration != first.generation) {
                // Metadata is legitimate but no fresh campaign lease: optional only.
                updateInfo = available
            }
        } else if (dismissedGeneration != first.generation) {
            updateInfo = available
        }
    }""")
    # Keep dialogs away from video, radio, intro, parental gates or kids.
    s=replace(s,"""        updateInfo?.let { update ->
            AlertDialog(
                onDismissRequest = { if (!updateBusy) updateInfo = null },
                title = {
                    Text("EpiMediaHub ${update.version} verfügbar", fontWeight = FontWeight.Bold)
                },""",
        """        val updateSafe = ManagedUpdatePolicy.safe(foreground, showIntro,
            u.screen == Screen.Home, u.screen is Screen.Player || u.liveBackgroundPlayer != null,
            radioBusy, !dashboardPaired || !v120LicenseState.allowsUse || kidsSessionActive ||
                u.pinPrompt != null || u.parentalChecking || showExitDialog ||
                (u.parentalSettings.lockMenu && !u.parentalMenuUnlocked))
        updateInfo?.takeIf { updateSafe }?.let { update ->
            val grant = managedGrant
            val required = grant?.let { current ->
                current.required(leaseClock, BuildConfig.VERSION_CODE, update.versionCode,
                    updateSafe, requiredSuppressed || dismissedGeneration == current.generation)
            } == true
            LaunchedEffect(update.versionCode, grant?.generation) {
                if (grant != null) ManagedUpdateClient.fetch(context.applicationContext, "offered", grant.generation)
            }
            fun deferUpdate() {
                dismissedGeneration = grant?.generation ?: "ordinary"
                grant?.let { current ->
                    scope.launch { ManagedUpdateClient.fetch(context.applicationContext, "deferred", current.generation) }
                }
                updateInfo = null
            }
            AlertDialog(
                properties = DialogProperties(dismissOnBackPress = !required && !updateBusy,
                    dismissOnClickOutside = !required && !updateBusy),
                onDismissRequest = { if (!updateBusy && !required) deferUpdate() },
                title = {
                    Text(if (required) "Pflichtupdate ${update.version}" else "EpiMediaHub ${update.version} verfügbar",
                        fontWeight = FontWeight.Bold)
                },""")
    s=replace(s,'''                            append(if (update.notes.isBlank()) "Eine neue Version ist verfügbar." else update.notes)''',
        '''                            if (required) append("Diese Version wird für den weiteren Betrieb benötigt. Android fragt vor der Installation wie gewohnt nach.\\n\\n")
                            append(if (update.notes.isBlank()) "Eine neue Version ist verfügbar." else update.notes)''')
    s=replace(s,'''                                    val launched = AppUpdateManager.installApk(context.applicationContext, update, apk, vm::stopPlaybackForUpdate)
                                    if (!launched) updateError = "Installation erlauben, zurückkehren und erneut Herunterladen wählen."
                                    else updateInfo = null
                                }.onFailure {
                                    updateError = it.message ?: "Update konnte nicht heruntergeladen werden."
                                }''',
        '''                                    val launched = AppUpdateManager.installApk(context.applicationContext, update, apk) {
                                        // Check again immediately before opening the installer.
                                        val current = vm.ui.value
                                        check(lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED) &&
                                            current.screen == Screen.Home && current.liveBackgroundPlayer == null &&
                                            !de.epimediahub.app.radio.RadioPlaybackService.activeForManagedUpdate()) {
                                            "Wiedergabe läuft. Update bitte später im Hauptmenü starten."
                                        }
                                    }
                                    if (!launched) {
                                        requiredSuppressed = true
                                        updateError = "Installation erlauben, zurückkehren und erneut Herunterladen wählen."
                                    } else {
                                        grant?.let { current ->
                                            scope.launch { ManagedUpdateClient.fetch(context.applicationContext, "installer_opened", current.generation) }
                                        }
                                        if (!required) updateInfo = null
                                    }
                                }.onFailure {
                                    if (it is CancellationException) throw it
                                    requiredSuppressed = true
                                    grant?.let { current ->
                                        scope.launch { ManagedUpdateClient.fetch(context.applicationContext, "failed", current.generation) }
                                    }
                                    updateError = it.message ?: "Update konnte nicht heruntergeladen werden."
                                }''')
    s=replace(s,'''                    TextButton(enabled = !updateBusy, onClick = { updateInfo = null },
            modifier = Modifier.v114FocusRing()
        ) {
                        Text("Später")
                    }''',
        '''                    TextButton(enabled = !updateBusy, onClick = {
                        if (required) (context as? Activity)?.finishAndRemoveTask()
                        else deferUpdate()
                    }, modifier = Modifier.v114FocusRing()) {
                        Text(if (required) "App beenden" else "Später")
                    }''')
    # Write only after every anchor has been verified.
    for name in ("ManagedUpdatePolicy.kt","ManagedUpdateClient.kt"):
        if (main/"data"/name).exists(): raise RuntimeError("Already applied")
    app.write_text(s)
    radio.write_text(r)
    for name in ("ManagedUpdatePolicy.kt","ManagedUpdateClient.kt"):
        shutil.copyfile(HERE/name,main/"data"/name)
    test.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(HERE/"ManagedUpdatePolicyTest.kt",test/"ManagedUpdatePolicyTest.kt")
    print("Applied managed updates to canonical app")
if __name__=="__main__":
    apply(Path(sys.argv[1]))
