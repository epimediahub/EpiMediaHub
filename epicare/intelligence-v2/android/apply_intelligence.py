#!/usr/bin/env python3
"""Stage after EpiCare/internationalization and the current TV overlay. No build or signing."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); here=Path(__file__).resolve().parent
main=root/"app/src/main/java/de/epimediahub/app"
data=main/"data"; ui=main/"ui"
staged={}
def edit(p,old,new,count=1):
    s=staged.get(p,p.read_text())
    if s.count(old)!=count:raise RuntimeError(f"Unknown preimage {p.name}: {old[:80]} ({s.count(old)})")
    staged[p]=s.replace(old,new)
edit(data/"V2100CareProtocol.kt",'setOf("snapshot","commands","claim")','setOf("snapshot","commands","claim","intelligence_policy")')
edit(data/"V2100CareClient.kt",'    fun diagnostic(playback:Boolean):JSONObject {','''    suspend fun intelligencePolicy(expectedToken:String):V2100Lease? {
        val result=request(expectedToken,"intelligence_policy")?:return null
        return V2100CareProtocol.verify(result.optJSONObject("envelope")?:return null,pin,expectedToken,"intelligence_policy",System.currentTimeMillis()/1000)
    }
    fun diagnostic(playback:Boolean):JSONObject {''')
edit(data/"V2100Remote.kt",'setOf("remote","monitor")','setOf("remote","monitor","intelligence")',2)
p=ui/"V2100CareUi.kt"
edit(p,'import de.epimediahub.app.data.V2100CareClient','import de.epimediahub.app.data.V2130CareAgent\nimport de.epimediahub.app.data.V2100CareClient')
edit(p,'    var monitorGrant by remember(client){mutableStateOf(client.token?.let{local.allowed(it,"monitor")}==true)}',
    '    var monitorGrant by remember(client){mutableStateOf(client.token?.let{local.allowed(it,"monitor")}==true)}\n    var intelGrant by remember(client){mutableStateOf(client.token?.let{local.allowed(it,"intelligence")}==true)}\n    var intelAvailable by remember{mutableStateOf(false)}')
edit(p,'        var monitorSynced:Boolean?=null','        var monitorSynced:Boolean?=null\n        var intelSynced:Boolean?=null')
edit(p,'if(monitorOwner!=current){monitorOwner=current;monitorSynced=null}','if(monitorOwner!=current){monitorOwner=current;monitorSynced=null;intelSynced=null}')
edit(p,'    execute:(V2100Command)->Boolean, content: @Composable () -> Unit)', '    repairProfile:String="", repair:(String,String)->Boolean={_,_->false},\n    execute:(V2100Command)->Boolean, content: @Composable () -> Unit)')
edit(p,'    val latestExecute by rememberUpdatedState(execute)','    val latestExecute by rememberUpdatedState(execute)\n    val latestRepair by rememberUpdatedState(repair)\n    val latestRepairProfile by rememberUpdatedState(repairProfile)')
edit(p,'V2100Telemetry.configure(null,false);V2100SelfHeal.configure(token,false);coordinator.invalidate()','V2130CareAgent.clear();V2100Telemetry.configure(null,false);V2100SelfHeal.configure(token,false);coordinator.invalidate()')
edit(p,'        if (!active || !client.configured) {','        if (!active || !client.configured) {\n            V2130CareAgent.clear()')
edit(p,'                monitorGrant=current?.let{local.allowed(it,"monitor")}==true','                monitorGrant=current?.let{local.allowed(it,"monitor")}==true\n                intelGrant=current?.let{local.allowed(it,"intelligence")}==true;intelAvailable=false\n                V2130CareAgent.clear()')
edit(p,'                    V2100Telemetry.configure(current,monitor && monitorSynced==true)','''                    V2100Telemetry.configure(current,monitor && monitorSynced==true)
                    // Only a signed capability in the existing snapshot enables the new request.
                    intelAvailable=snapshot.optBoolean("intelligence_available")
                    val desiredIntel=intelGrant && monitorGrant && monitorEnabled && monitorSynced==true
                    if(intelAvailable && intelSynced!=desiredIntel && client.token==current) {
                        if(client.request(current,"intelligence_consent",JSONObject().put("enabled",desiredIntel))?.optBoolean("ok")==true)
                            intelSynced=desiredIntel
                    }
                    val intelLease=if(monitor && monitorSynced==true && intelAvailable)
                        client.intelligencePolicy(current) else null
                    V2130CareAgent.configure(current,intelLease,monitorGrant && monitorEnabled && monitorSynced==true && client.token==current)
                    if(V2130CareAgent.enabled()) {
                        V2130CareAgent.execute(latestRepairProfile,latestIdle() && !opened && latestAllowed &&
                            selfHealEnabled && android.os.SystemClock.elapsedRealtime()<leaseUntil,latestRepair)
                        for(event in V2130CareAgent.payload(current)) {
                            if(!monitorGrant || !monitorEnabled || client.token!=current || !V2130CareAgent.enabled() || intelSynced!=(intelGrant && monitorGrant && monitorEnabled && monitorSynced==true))break
                            if(client.request(current,"intelligence_event",event)?.optBoolean("ok")==true)
                                V2130CareAgent.ack(current,event.getString("id")) else break
                        }
                    }''')
edit(p,'if(selfHealEnabled && latestIdle() && !opened && latestAllowed && android.os.SystemClock.elapsedRealtime()<leaseUntil){','if(!V2130CareAgent.enabled() && selfHealEnabled && latestIdle() && !opened && latestAllowed && android.os.SystemClock.elapsedRealtime()<leaseUntil){')
edit(p,'} else V2100Telemetry.configure(current,false)','} else {V2130CareAgent.clear();V2100Telemetry.configure(current,false)}')
# Note that the international overlay also has a revoke branch with telemetry reset.
edit(p,'else {monitorGrant=false;V2100Telemetry.configure(null,false)}','else {monitorGrant=false;V2130CareAgent.clear();V2100Telemetry.configure(null,false)}')
edit(p,'                monitorAllowed=if(monitorEnabled || monitorGrant)monitorGrant else null,','                monitorAllowed=if(monitorEnabled || monitorGrant)monitorGrant else null,\n                intelAllowed=if(intelAvailable && monitorGrant && monitorEnabled)intelGrant else null,')
edit(p,'    supportEnabled:Boolean=true,remoteAllowed:Boolean?=null,monitorAllowed:Boolean?=null,','    supportEnabled:Boolean=true,remoteAllowed:Boolean?=null,monitorAllowed:Boolean?=null,intelAllowed:Boolean?=null,')
edit(p,'                    if(monitorAllowed!=null)add((if(monitorAllowed)"Fehlerüberwachung beenden" else "Fehlerüberwachung erlauben") to {if(monitorAllowed)onPermission("monitor",false)else stage="monitor_confirm"})',
    '                    if(monitorAllowed!=null)add((if(monitorAllowed)"Fehlerüberwachung beenden" else "Fehlerüberwachung erlauben") to {if(monitorAllowed)onPermission("monitor",false)else stage="monitor_confirm"})\n                    if(intelAllowed!=null)add((if(intelAllowed)"Automatische Meldungen beenden" else "Automatische Meldungen erlauben") to {if(intelAllowed)onPermission("intelligence",false)else stage="intel_confirm"})')
edit(p,'            "remote_confirm","monitor_confirm"->{','''            "intel_confirm"->{
                say("EpiCare darf ungelöste technische Fehler automatisch an deinen zuständigen Support melden. Keine Titel oder Zugangsdaten. Du kannst diese Freigabe jederzeit widerrufen.")
                action(epiText("Erlauben"),true){onPermission("intelligence",true);stage="settings"}
                back("settings")
            }
            "remote_confirm","monitor_confirm"->{''')
edit(p,'                    if(client.token==owner){\n                        if(!value) {','''                    if(client.token==owner){
                        if(key=="intelligence"){
                            if(!value)intelGrant=false
                            scope.launch {
                                val saved=withContext(Dispatchers.IO){local.set(owner,key,value)}
                                if(saved && client.token==owner){
                                    intelGrant=value
                                    if(!value)client.request(owner,"intelligence_consent",JSONObject().put("enabled",false))
                                }
                            }
                        } else {
                        if(!value) {''')
edit(p,'                                if(!value)client.request(owner,if(key=="remote")"remote_permission" else "consent",JSONObject().put("enabled",false))\n                            }\n                        }\n                    }','''                                if(!value)client.request(owner,if(key=="remote")"remote_permission" else "consent",JSONObject().put("enabled",false))
                            }
                        }
                        }
                    }''')
edit(main/"EpiMediaHubApp.kt",'          execute=vm::v2100ExecuteMaintenance) {','          repairProfile=u.active?.id.orEmpty(),repair=vm::v2130RefreshVod,\n          execute=vm::v2100ExecuteMaintenance) {')
p=main/"MainViewModel.kt"
edit(p,'    private var v1110ForcePending=false','''    private var v1110ForcePending=false
    private var v2130ForceVod:Pair<String,String>?=null
    internal fun v2130RefreshVod(profile:String,component:String):Boolean {
        if(!v2100MaintenanceReady() || _ui.value.active?.id!=profile ||
            component !in setOf(MediaKind.MOVIE.name,MediaKind.SERIES.name))return false
        v2130ForceVod=profile to component
        v1110LastKey="";v1110LastCheck=0
        return true
    }''')
edit(p,'        if(!v1110ForcePending && v1110LastKey==key && now-v1110LastCheck<60_000L)return','        if(v2130ForceVod==null && !v1110ForcePending && v1110LastKey==key && now-v1110LastCheck<60_000L)return')
edit(p,'        val refreshAll=v1110ForcePending\n        v1110ForcePending=false','        val refreshAll=v1110ForcePending\n        val targetedRefresh=v2130ForceVod;v2130ForceVod=null\n        v1110ForcePending=false')
edit(p,'                    if(!refreshAll && !V1108CatalogueCache.refreshDue(last,System.currentTimeMillis())){','                    val forceThis=refreshAll || targetedRefresh==(profile.id to kind.name)\n                    if(!forceThis && !V1108CatalogueCache.refreshDue(last,System.currentTimeMillis())){')
edit(p,'                    if(!refreshAll && v1110Attempts[attempt]?.let','                    if(!forceThis && v1110Attempts[attempt]?.let')
edit(p,'                        V1110CacheStatus.set(profile,kind,"Bereit · "+rows)','                        V1110CacheStatus.set(profile,kind,"Bereit · "+rows)\n                        de.epimediahub.app.data.V2130CareAgent.observation(profile.id,kind.name,true)')
edit(p,'                    if(error is android.database.sqlite.SQLiteException)V2100SelfHeal.failure("refresh_vod")','''                    if(error is android.database.sqlite.SQLiteException){
                        if(de.epimediahub.app.data.V2130CareAgent.failure(profile.id,kind.name,"vod"))
                            de.epimediahub.app.data.V2130CareAgent.observation(profile.id,kind.name,false)
                        else V2100SelfHeal.failure("refresh_vod")
                    }''')
# Require positive upstream 502/503/504 responses from every attempted
# endpoint. A local connection failure or mixed errors are not provider evidence.
p=data/"V129JsonRows.kt"
edit(p,'internal object V129JsonRows {','internal class V2130ProviderUnavailable:IllegalStateException("Provider metadata temporarily unavailable")\n\ninternal object V129JsonRows {')
edit(p,'        var failure: Exception? = null','        var failure: Exception? = null\n        var allUnavailable=urls.isNotEmpty()')
edit(p,'            catch (error: Exception) { failure = error }','            catch (error: Exception) { failure = error; if(error !is V2130ProviderUnavailable)allUnavailable=false }')
edit(p,'        // Never expose provider credentials or a full URL in UI/errors.','        if(allUnavailable)throw V2130ProviderUnavailable()\n        // Never expose provider credentials or a full URL in UI/errors.')
edit(p,'                    check(code in 200..299) { "Katalog HTTP $code" }','                    if(code in setOf(502,503,504))throw V2130ProviderUnavailable()\n                    check(code in 200..299) { "Katalog HTTP $code" }')
p=data/"XtreamClient.kt"
edit(p,'        return try { request(extra).filter { it.id.isNotBlank() }.distinctBy { it.id } }','''        return try {
            val result=request(extra).filter { it.id.isNotBlank() }.distinctBy { it.id }
            if(requestedCategory.isBlank() && result.isNotEmpty())V2130CareAgent.provider(p.id,kind.name,p.server,true)
            result
        }''')
edit(p,'            if (requestedCategory.isBlank()) throw failure','''            if (requestedCategory.isBlank()) {
                if(failure is V2130ProviderUnavailable)V2130CareAgent.provider(p.id,kind.name,p.server,false)
                throw failure
            }''')
# No automatic repair on an ordinary network timeout or empty catalogue.
for name in ("V2130CareAgent.kt","V2130RepairEngine.kt"):
    staged[data/name]=(here/name).read_text()
staged[root/"app/src/test/java/de/epimediahub/app/data/V2130RepairEngineTest.kt"]=(here/"V2130RepairEngineTest.kt").read_text()
# Extend the existing remote-support chapter, retaining its original interactive
# demonstration and the skin-specific scrolling layout.
edit(ui/"V2006GuideContent.kt",
    '"Unter Fernwartung beenden kannst du die Freigabe jederzeit widerrufen. Andere Apps und Zugangsdaten sind nicht Teil der Fernwartung."),"Freigabe ausprobieren",2),',
    '"Unter Fernwartung beenden kannst du die Freigabe jederzeit widerrufen. Andere Apps und Zugangsdaten sind nicht Teil der Fernwartung.",\n'
    '            "Wenn Fehlerüberwachung und automatische Reparaturen aktiviert sind, kann EpiCare in einer Nutzungspause einen fehlerhaften Katalog oder das TV-Programm erneut abrufen, den Speicher entlasten und eine zuvor sichere VPN-Verbindung wiederherstellen. Im Player kann EpiCare den vorhandenen Alternativstream oder Kompatibilitätsplayer überwachen. Erst eine erfolgreiche Kontrolle zählt als behoben.",\n'
    '            "Unter Automatische Meldungen erlauben kannst du ungelöste Fehler freiwillig an den zuständigen Support senden lassen. Einen offenen Fall findest du unter Meine Meldungen. Widerrufen kannst du die Freigabe im selben Menü."),"Freigabe ausprobieren",2),')
# All older lessons retain exactly two actionable steps. The expanded remote
# support lesson deliberately has four; both wide and compact layouts already
# display all steps in a scrollable column. Keep the chapter-count, practice,
# phase and navigation assertions intact, and verify the four-step exception.
guide_test=root/"app/src/test/java/de/epimediahub/app/ui/V2006GuideContentTest.kt"
edit(guide_test,'it.steps.size==2 && it.title.isNotBlank()',
    'it.steps.size==(if(it.id==V2006GuideId.REMOTE_SUPPORT)4 else 2) && it.steps.all{step->step.isNotBlank()} && it.title.isNotBlank()')
edit(guide_test,'    @Test fun everyPracticeCyclesAndCanReset(){','''    @Test fun intelligenceGuideRetainsConsentAndRepairVerification(){
        val lesson=V2006GuideContent.lessons.single{it.id==V2006GuideId.REMOTE_SUPPORT}
        assertEquals(4,lesson.steps.size)
        assertEquals(4,lesson.steps.toSet().size)
        assertTrue(lesson.steps.all{it.isNotBlank()})
        assertTrue(V2006GuideContent.chapters(false,2103).any{it.id==V2006GuideId.REMOTE_SUPPORT})
    }
    @Test fun everyPracticeCyclesAndCanReset(){''')
# Current internationalization writes a German-key, five-column TSV.
# Discover the exact catalog by its first two known keys; never patch arbitrary files.
candidates=[]
for asset in (root/"app/src/main/assets").rglob("*.tsv"):
    content=asset.read_text()
    if "Sprache\tLanguage\tLingua\tDil\tJęzyk" in content and "App-Sprache\tApp language" in content:candidates.append(asset)
if len(candidates)!=1:raise RuntimeError("Expected one internationalization catalog")
catalog=candidates[0];existing=catalog.read_text()
keys={line.split("\t")[0] for line in existing.splitlines() if line and not line.startswith("#")}
rows=[line for line in (here/"translations.tsv").read_text().splitlines() if line.split("\t")[0] not in keys]
staged[catalog]=existing.rstrip()+"\n"+"\n".join(rows)+"\n"
for p,s in staged.items():
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
print("Staged",len(staged),"Android files; no version bump, build or release")
