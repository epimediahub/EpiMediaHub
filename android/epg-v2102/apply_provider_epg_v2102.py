#!/usr/bin/env python3
"""Fail closed if the verified 2.1.1 source anchors differ. No server changes."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
main=root/"app/src/main/java/de/epimediahub/app"
test=root/"app/src/test/java/de/epimediahub/app"
changes={}
def edit(p,old,new,count=1):
    s=changes.get(p,p.read_text())
    actual=s.count(old)
    if actual!=count:raise SystemExit(f"Unexpected preimage: {p.name}: {old[:95]!r}: {actual} != {count}")
    changes[p]=s.replace(old,new)
m=main/"MainViewModel.kt"
# refreshProfiles() calls set() during construction. Initialize before init.
edit(m,'    private var v163EpgRevision = 0L','    // Direct provider guide storage must exist before startup refreshProfiles().\n    private val v2102ProviderGuides = java.util.concurrent.ConcurrentHashMap<String,List<EpgItem>>()\n    private var v163EpgRevision = 0L')
edit(m,'    private val v1102FallbackGuides = linkedMapOf<String, List<EpgItem>>()','''    private val v1102FallbackGuides = linkedMapOf<String, List<EpgItem>>()
    private fun v2102RememberProvider(profile:PlaylistProfile,item:MediaEntry,rows:List<EpgItem>,now:Long) {
        if(!V2102ProviderEpg.eligible(item) || rows.isEmpty())return
        val key=v1102GuideKey(profile,item)
        val old=v2102ProviderGuides[key].orEmpty()
        if(V2102ProviderEpg.current(rows,now)==null && V2102ProviderEpg.current(old,now)!=null)return
        v2102ProviderGuides[key]=rows
        while(v2102ProviderGuides.size>96){
            val remove=v2102ProviderGuides.keys.firstOrNull{it!=key}?:break
            v2102ProviderGuides.remove(remove)
        }
    }
    private fun v2102Display(key:String,guide:V1102Guide?,fallback:List<EpgItem>,now:Long)=
        V2102ProviderEpg.resolve(guide,v2102ProviderGuides[key].orEmpty(),fallback,now)
    private fun v2102CurrentDirect(profile:PlaylistProfile,item:MediaEntry,visible:List<EpgItem>,now:Long):EpgItem? =
        if(V2102ProviderEpg.eligible(item))V2102ProviderEpg.current(v2102ProviderGuides[v1102GuideKey(profile,item)].orEmpty(),now)
        else V2102ProviderEpg.current(visible,now)
    // Sports/tuning must continue to use the old strict external-guide semantics.
    internal fun v2102AutomationEpg(item:MediaEntry,visible:List<EpgItem>,now:Long):EpgItem? {
        val p=_ui.value.active?:return null
        if(item.sourceProfileId.ifBlank{p.id}!=p.id)return null
        val key=v1102GuideKey(p,item)
        val external=v1102VerifiedGuides[key]
        val raw=if(V2004EpgDisplay.controls(external))V2004EpgDisplay.effective(external,emptyList(),now) else visible
        return V163Epg.current(raw,now)
    }''')
edit(m,'filtered[id]=V2004EpgDisplay.effective(guide,emptyList(),now)','filtered[id]=v2102Display(key,guide,emptyList(),now)')
edit(m,'val effective=V2004EpgDisplay.effective(guide,emptyList(),now)','val effective=v2102Display(key,guide,emptyList(),now)')
edit(m,'        v1102FallbackGuides.clear()\n        v1100Stop()','        v1102FallbackGuides.clear()\n        v2102ProviderGuides.clear()\n        v1100Stop()')
edit(m,'            v1102FallbackGuides.clear()\n            v163EpgRevision++','            v1102FallbackGuides.clear()\n            v2102ProviderGuides.clear()\n            v163EpgRevision++')
# Profile-key changes invalidate the directly obtained data and in-flight requests.
edit(m,'            v163EpgRevision++\n            v163EpgQueue.clear()\n            v2004EpgQueue.clear()\n            v2004EpgChecked.clear()\n        }\n        val refresh','            v163EpgRevision++\n            v2102ProviderGuides.clear()\n            v163EpgQueue.clear()\n            v2004EpgQueue.clear()\n            v2004EpgChecked.clear()\n        }\n        val refresh')
edit(m,'                set { state -> state.copy(epgLoading = false,\n        epg = V166EpgMerge.merge(state.epg, map, System.currentTimeMillis() / 1000L)) }','''                val now=System.currentTimeMillis()/1000L
                val audited=entries.filter{it.id in map && V2102ProviderEpg.eligible(it)}
                audited.forEach{item->map[item.id]?.let{v2102RememberProvider(p,item,it,now)}}
                set { state ->
                    var merged=V2102ProviderEpg.merge(state.epg,map,now)
                    audited.forEach{item->
                        val direct=v2102ProviderGuides[v1102GuideKey(p,item)].orEmpty()
                        if(V2102ProviderEpg.current(direct,now)!=null)merged=merged+(item.id to direct)
                    }
                    state.copy(epgLoading=false,epg=merged)
                }''')
edit(m,'if(!V2004EpgDisplay.controls(cached))v1102PlaylistEpg(item,primary)','if(V2102ProviderEpg.eligible(item) || !V2004EpgDisplay.controls(cached))v1102PlaylistEpg(item,primary)')
edit(m,'val effective=V2004EpgDisplay.effective(result,v1102FallbackGuides[key].orEmpty(),instant)','val effective=v2102Display(key,result,v1102FallbackGuides[key].orEmpty(),instant)')
edit(m,'val display=V2004EpgDisplay.effective(previous,emptyList(),instant)','val display=v2102Display(key,previous,emptyList(),instant)')
edit(m,'        val guide=v1102VerifiedGuides[v1102GuideKey(p,item)]\n        val now=System.currentTimeMillis()/1000','''        val guideKey=v1102GuideKey(p,item)
        val guide=v1102VerifiedGuides[guideKey]
        val now=System.currentTimeMillis()/1000
        if(V2102ProviderEpg.eligible(item)){
            if(V2102ProviderEpg.current(provider,now)!=null)return provider
            val direct=v2102ProviderGuides[guideKey].orEmpty()
            if(V2102ProviderEpg.current(direct,now)!=null)return direct
        }''')
edit(m,'''        if (item.kind != MediaKind.LIVE ||
            V163Epg.current(state.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L) != null) return
        val p = state.active ?: return
        if (item.sourceProfileId.isNotBlank() && item.sourceProfileId != p.id) return''','''        if (item.kind != MediaKind.LIVE) return
        val p = state.active ?: return
        if (item.sourceProfileId.isNotBlank() && item.sourceProfileId != p.id) return
        if(v2102CurrentDirect(p,item,state.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)return''')
edit(m,'if (V163Epg.current(_ui.value.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L) != null)','if (v2102CurrentDirect(p,item,_ui.value.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)')
edit(m,'XtreamClient(p).shortEpg(item.id, requireCurrent = true)','XtreamClient(p).shortEpg(item.id, requireCurrent = true, displayOnly = true)')
edit(m,'                list.singleOrNull{it.start<=instant && instant<it.end}?.let{event->','''                v2102RememberProvider(p,item,list,instant)
                if(V163Epg.current(list,instant)==null)v1103DirectGuides.remove(guideKey)
                list.singleOrNull{it.start<=instant && instant<it.end}?.let{event->''')
edit(m,'val merged=V166EpgMerge.merge(state.epg,mapOf(item.id to list),now)','val merged=V2102ProviderEpg.merge(state.epg,mapOf(item.id to list),now)')
edit(m,'''                    if(V2004EpgDisplay.controls(guide))
                        state.copy(epg=merged+(item.id to V2004EpgDisplay.effective(guide,list,now)))
                    else state.copy(epg=merged)''','''                    val direct=v2102ProviderGuides[guideKey].orEmpty()
                    if(V2102ProviderEpg.current(direct,now)!=null)
                        state.copy(epg=merged+(item.id to direct))
                    else if(V2004EpgDisplay.controls(guide))
                        state.copy(epg=merged+(item.id to v2102Display(guideKey,guide,list,now)))
                    else state.copy(epg=merged)''')
edit(m,'            V163Epg.current(list, System.currentTimeMillis() / 1000L) != null','            V2102ProviderEpg.current(list,System.currentTimeMillis()/1000L)!=null')
# Do not convert a display-only provider or borrowed row to trusted On Demand.
edit(m,'        val direct=v1103DirectGuides[key]\n','''        if(V2102ProviderEpg.eligible(item) &&
            V163Epg.current(v2102ProviderGuides[key].orEmpty(),now)==null)return null
        val direct=v1103DirectGuides[key]
''')
edit(m,'val current = V163Epg.current(state.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L)','val current = v2102AutomationEpg(item,state.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)')
# Both short and full provider responses remain raw; only the display-only request
# may skip a redundant full-table download for the demonstrated same-title overlap.
x=main/"data/XtreamClient.kt"
edit(x,'fun shortEpg(streamId: String, requireCurrent: Boolean = false): List<EpgItem>','fun shortEpg(streamId: String, requireCurrent: Boolean = false, displayOnly: Boolean = false): List<EpgItem>')
edit(x,'if (!requireCurrent || V163Epg.current(short, now) != null) return short','''if (!requireCurrent || V163Epg.current(short, now) != null ||
            displayOnly && de.epimediahub.app.ui.V2102ProviderEpg.current(short,now)!=null) return short''')
edit(x,'return if (V163Epg.current(complete, now) != null) complete','''return if (V163Epg.current(complete, now) != null ||
            displayOnly && de.epimediahub.app.ui.V2102ProviderEpg.current(complete,now)!=null) complete''')
for rel in ("V163EpgBanner.kt","V163LiveInfo.kt","V1100SimpleUi.kt"):
    p=main/"ui"/rel
    edit(p,'V163Epg.current(events, now)','V2102ProviderEpg.current(events, now)')
    if rel!="V163EpgBanner.kt":edit(p,'V163Epg.next(events, now)','V2102ProviderEpg.next(events, now)')
edit(main/"ui/V163EpgBanner.kt",'V163Epg.current(latest, now)','V2102ProviderEpg.current(latest, now)')
edit(main/"ui/PlayerScreen.kt",'''val currentEpg = de.epimediahub.app.data.V163Epg.current(
            u.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L)''','''val currentEpg = vm.v2102AutomationEpg(item,
            u.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L)''')
edit(main/"ui/V075LiveTv.kt",'''    val currentIndex = epg.indexOfFirst { now >= it.start && now < it.end }
    val current = if (currentIndex >= 0) epg[currentIndex] else epg.firstOrNull()
    val next = if (currentIndex >= 0) epg.getOrNull(currentIndex + 1) else epg.getOrNull(1)''','''    val current = V2102ProviderEpg.current(epg,now)
    val next = V2102ProviderEpg.next(epg,now)''')
edit(main/"ui/Screens.kt",'private fun nowEvent(list:List<EpgItem>):EpgItem?{val n=System.currentTimeMillis()/1000;return list.firstOrNull{n>=it.start&&n<it.end}}','private fun nowEvent(list:List<EpgItem>):EpgItem?=V2102ProviderEpg.current(list,System.currentTimeMillis()/1000L)')
edit(main/"ui/V035Screens.kt",'''private fun currentEpg35(items: List<EpgItem>): EpgItem? {
    val now = System.currentTimeMillis()
    return items.firstOrNull { now in it.start until it.end } ?: items.firstOrNull { it.end > now }
}
private fun clock35(ms: Long): String = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(ms))''','''private fun currentEpg35(items: List<EpgItem>): EpgItem? =
    V2102ProviderEpg.current(items,System.currentTimeMillis()/1000L)
private fun clock35(seconds: Long): String = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(seconds*1000L))''')
b=root/"app/build.gradle.kts"
edit(b,"versionCode = 2101","versionCode = 2102")
edit(b,'versionName = "2.1.1"','versionName = "2.1.2"')
for dest,src in ((main/"ui/V2102ProviderEpg.kt",here/"V2102ProviderEpg.kt"),(test/"ui/V2102ProviderEpgTest.kt",here/"V2102ProviderEpgTest.kt")):
    if dest.exists():raise SystemExit("Unexpected existing "+str(dest))
    changes[dest]=src.read_text()
# Reject accidental late initialization before writing the overlay.
vm_source=changes[m]
assert vm_source.count("private val v2102ProviderGuides =")==1
assert vm_source.index("private val v2102ProviderGuides =") < vm_source.index("    init {")
for p,s in changes.items():p.write_text(s)
print("PASS: EPG display and provider recovery overlay",len(changes),"files")
