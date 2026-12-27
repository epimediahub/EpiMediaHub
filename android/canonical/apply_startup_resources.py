#!/usr/bin/env python3
"""Bound ordinary image caches and remove redundant cold-start work."""
from pathlib import Path
import shutil
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
here=Path(__file__).resolve().parent
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"Startup anchor {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
def edit(p,a,b):
    p.write_text(once(p.read_text(),a,b))
p=project/"app/src/main/AndroidManifest.xml"
edit(p,"    <application\n","    <application\n        android:name=\"de.epimediahub.app.EpiApplication\"\n")
shutil.copy2(here/"EpiApplication.kt",root)
shutil.copy2(here/"V2000ResourcePolicy.kt",root/"data")
shutil.copy2(here/"V2000ResourcePolicyTest.kt",project/"app/src/test/java/de/epimediahub/app/data")
# The separate bundled-skin loader does not need its own HTTP disk cache.
p=root/"ui/V131SkinArtwork.kt"
edit(p,"            .allowHardware(false).crossfade(false).build().also { pictureLoader = it }",
    "            .diskCache(null).allowHardware(false).crossfade(false).build().also { pictureLoader = it }")
# Keep lifecycle cleanup and scheduling; foreground sync already lives in EpiMediaHubApp.
p=root/"MainActivity.kt"
s=p.read_text()
a=s.index("        lifecycleScope.launch(Dispatchers.IO) {")
b=s.index("        val tv = isAndroidTv(this)",a)
s=s[:a]+'''        lifecycleScope.launch(Dispatchers.IO) {
            V133UpdateStorage.cleanupInstalled(applicationContext)
            DashboardSyncWorker.schedule(applicationContext, immediateSync = false)
        }
'''+s[b:]
for imp in ("DeviceSyncResult","SetupCodeProvisioning"):
    s=s.replace("import de.epimediahub.app.data."+imp+"\n","")
s=s.replace("import kotlinx.coroutines.withContext\n","")
p.write_text(s)
p=root/"data/DashboardSyncWorker.kt"
s=p.read_text()
s=once(s,"fun schedule(context: Context) {","fun schedule(context: Context, immediateSync: Boolean = true) {")
s=once(s,"            val immediate = OneTimeWorkRequestBuilder<DashboardSyncWorker>()",
    "            if (!immediateSync) return\n            val immediate = OneTimeWorkRequestBuilder<DashboardSyncWorker>()")
# Pairing still schedules immediate work; a fresh process already syncs in the foreground.
s=once(s,"                .setConstraints(constraints)\n                .build()\n            WorkManager.getInstance(app).enqueueUniquePeriodicWork(",
    "                .setConstraints(constraints)\n                .setInitialDelay(15, TimeUnit.MINUTES)\n                .build()\n            WorkManager.getInstance(app).enqueueUniquePeriodicWork(")
p.write_text(s)
# The worker and foreground caller share one sync lock; all current callers are on IO.
p=root/"data/SetupCodeProvisioning.kt"
edit(p,"    fun sync(context: Context): DeviceSyncResult {","    @Synchronized\n    fun sync(context: Context): DeviceSyncResult {")
p=root/"EpiMediaHubApp.kt"
s=p.read_text()
s=once(s,"import androidx.lifecycle.LifecycleEventObserver","import androidx.lifecycle.LifecycleEventObserver\nimport androidx.lifecycle.repeatOnLifecycle\nimport de.epimediahub.app.data.V2000ResourcePolicy")
a=s.index("    androidx.compose.runtime.LaunchedEffect(u.playlists,u.active?.id,demandCacheEnabled){")
b=s.index("    androidx.compose.runtime.LaunchedEffect(isTv",a)
s=s[:a]+s[b:]
s=once(s,"    val lifecycleOwner = LocalLifecycleOwner.current\n    DisposableEffect(lifecycleOwner)",
    '''    val lifecycleOwner = LocalLifecycleOwner.current
    var foreground by remember(lifecycleOwner) {
        mutableStateOf(lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED))
    }
    DisposableEffect(lifecycleOwner)''')
s=once(s,"            if (event == Lifecycle.Event.ON_START) vm.refreshPlaylistsAtAppStart()\n            if (event == Lifecycle.Event.ON_STOP) vm.lockParentalSession()",
    '''            if (event == Lifecycle.Event.ON_START) {
                foreground = true
                vm.refreshPlaylistsAtAppStart()
            }
            if (event == Lifecycle.Event.ON_STOP) {
                foreground = false
                vm.lockParentalSession()
            }''')
s=once(s,'''    LaunchedEffect(context) {
        while (true) {
            val sync = withContext(Dispatchers.IO) { SetupCodeProvisioning.sync(context.applicationContext) }
            when (sync) {
                is DeviceSyncResult.Success -> vm.refreshProfiles()
                DeviceSyncResult.Revoked -> {
                    dashboardPaired = false
                    vm.refreshProfiles()
                }
                is DeviceSyncResult.Error -> Unit
            }
            delay(30_000L)
        }
    }''','''    LaunchedEffect(context,lifecycleOwner) {
        lifecycleOwner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                val sync = withContext(Dispatchers.IO) { SetupCodeProvisioning.sync(context.applicationContext) }
                when (sync) {
                    is DeviceSyncResult.Success -> vm.refreshProfiles()
                    DeviceSyncResult.Revoked -> {
                        dashboardPaired = false
                        vm.refreshProfiles()
                    }
                    is DeviceSyncResult.Error -> Unit
                }
                delay(30_000L)
            }
        }
    }''')
s=once(s,'''    val v134Ready = de.epimediahub.app.vpn.v134RouteReady(context, u.active?.id?.toString())''',
    '''    val v134Ready = de.epimediahub.app.vpn.v134RouteReady(context, u.active?.id?.toString())
    val resourceBudget = remember(context) { EpiApplication.resourceBudget(context) }
    val catalogueAllowed = V2000ResourcePolicy.catalogueAllowed(showIntro,dashboardPaired,
        v120LicenseState.allowsUse,v134Ready,demandCacheEnabled,foreground)
    LaunchedEffect(u.playlists,u.active?.id,catalogueAllowed) {
        if(!catalogueAllowed) return@LaunchedEffect
        delay(3000L)
        while(true){
            vm.v1108WarmCatalogue()
            delay(60_000L)
        }
    }
    LaunchedEffect(showIntro,dashboardPaired,v120LicenseState.allowsUse) {
        if (!showIntro && dashboardPaired && v120LicenseState.allowsUse) {
            androidx.compose.runtime.withFrameNanos {
                android.util.Log.i("EpiStartup","intro complete; licensed content frame scheduled")
            }
        }
    }''')
s=once(s,"        if (V160IntroWarmupPolicy.allowed(showIntro, dashboardPaired,",
    "        if (!resourceBudget.constrained && V160IntroWarmupPolicy.allowed(showIntro, dashboardPaired,")
p.write_text(s)
# No parallel speculative catalogue load while existing Live metadata warmup is still finishing.
p=root/"MainViewModel.kt"
edit(p,"        if(force)v1110ForcePending=true\n",
    "        if(force)v1110ForcePending=true\n        if(v160LiveWarmJob?.isCompleted==false)return\n")
print("2.0 bounded image loader, startup scheduling and gated catalogue work installed.")
