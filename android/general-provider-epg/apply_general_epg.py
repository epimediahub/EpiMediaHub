#!/usr/bin/env python3
"""Source-only overlay after 2.1.2 EPG patch; fail on mismatched anchors."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); here=Path(__file__).resolve().parent
main=root/'app/src/main/java/de/epimediahub/app'
test=root/'app/src/test/java/de/epimediahub/app/data'
changes={}
def edit(p,old,new,count=1):
    s=changes.get(p,p.read_text()); n=s.count(old)
    if n!=count: raise SystemExit(f'Unexpected preimage {p.name}: {old[:95]!r}: {n} != {count}')
    changes[p]=s.replace(old,new)
m=main/'MainViewModel.kt'
edit(m,'    private var v163EpgRevision = 0L','''    private data class V2113Snapshot(val key:String,val serial:Long,val rows:Map<String,List<EpgItem>>,
        val sisters:Map<String,V2113EpgPolicy.Source>)
    private data class V2113Selection(val serial:Long,val at:Long,val result:V2113EpgPolicy.Resolution)
    private var v2113Snapshot:V2113Snapshot? = null
    private var v2113XmlJob:kotlinx.coroutines.Job? = null
    private var v2113XmlAttempt = Long.MIN_VALUE
    private var v2113Serial = 0L
    private val v2113Selections = java.util.concurrent.ConcurrentHashMap<String,V2113Selection>()
    private var v163EpgRevision = 0L''')
edit(m,'                _ui.compareAndSet(current,current.copy(epg=filtered))','''                v2113Selections.forEach { (key,selection) ->
                    if(key.startsWith(prefix)) filtered[key.removePrefix(prefix)] = selection.result.rows
                }
                _ui.compareAndSet(current,current.copy(epg=filtered))''')
edit(m,'        val state = if(guideProfile != null && proposed.epg !== old.epg && v1102VerifiedGuides.isNotEmpty()) {','''        val state = if(guideProfile != null && proposed.epg !== old.epg &&
            (v1102VerifiedGuides.isNotEmpty() || v2113Selections.isNotEmpty())) {''')
edit(m,'            if(corrected===proposed.epg)proposed else proposed.copy(epg=corrected)','''            v2113Selections.forEach { (key,selection) ->
                if(key.startsWith(prefix)) corrected=corrected+(key.removePrefix(prefix) to selection.result.rows)
            }
            if(corrected===proposed.epg)proposed else proposed.copy(epg=corrected)''')
edit(m,'            v2102ProviderGuides.clear()','            v2102ProviderGuides.clear()\n            v2113Reset()',2)
edit(m,'        v2102ProviderGuides.clear()\n        v1100Stop()','        v2102ProviderGuides.clear()\n        v2113Reset()\n        v1100Stop()')
# Keep the signed EpiCare maintenance command compatible with the new reference cache.
if 'v163EpgRevision++;v163EpgQueue.clear();v2004EpgQueue.clear();v2004EpgChecked.clear()' in m.read_text():
    edit(m,'v163EpgRevision++;v163EpgQueue.clear();v2004EpgQueue.clear();v2004EpgChecked.clear()',
        'v163EpgRevision++;v163EpgQueue.clear();v2004EpgQueue.clear();v2004EpgChecked.clear();v2113Reset()')

edit(m,'''            if (kind == MediaKind.LIVE) v191ScheduleSportIndex(
                profile.id, catalogueKey(profile, MediaKind.LIVE), catalogue.rows)''','''            if (kind == MediaKind.LIVE) {
                v191ScheduleSportIndex(profile.id, catalogueKey(profile, MediaKind.LIVE), catalogue.rows)
                v2113ScheduleXml(profile)
            }''')
edit(m,'        entries.take(4).forEach { ensureEpg(it) }\n        val revision','''        entries.take(4).forEach { ensureEpg(it) }
        // Xtream must use the single resolver, not a second raw prefetch that races it.
        if(p.type == PlaylistType.XTREAM)return
        val revision''')
edit(m,'    private val v1103DirectGuides =','''    private fun v2113Reset() {
        v2113XmlJob?.cancel()
        v2113XmlJob=null
        v2113Snapshot=null
        v2113XmlAttempt=Long.MIN_VALUE
        v2113Selections.clear()
    }

    private fun v2113ScheduleXml(profile:PlaylistProfile) {
        if(profile.type != PlaylistType.XTREAM || v2113XmlJob?.isActive==true)return
        val key=catalogueKey(profile,MediaKind.LIVE)
        val elapsed=android.os.SystemClock.elapsedRealtime()
        val retry=if(v2113Snapshot?.key==key) 2*3600_000L else 15*60_000L
        if(v2113XmlAttempt!=Long.MIN_VALUE && elapsed-v2113XmlAttempt<retry)return
        v2113XmlAttempt=elapsed
        val revision=v163EpgRevision
        val catalogue=libraryCatalogCache[key]?.rows.orEmpty()
        v2113XmlJob=viewModelScope.launch {
            val result=try {
                withContext(Dispatchers.IO) {
                    val context=currentCoroutineContext()
                    val all=catalogue.values.asSequence().flatten().distinctBy{it.id}.toList()
                    val ids=all.map{it.epgId.trim()}.filter{it.isNotBlank() && !it.equals("null",true)}.toSet()
                    val sisters=V2113EpgPolicy.sisters(all){context.ensureActive()}
                    V2113XmlFeed.fetch(profile,ids){context.ensureActive()} to sisters
                }
            }catch(c:kotlinx.coroutines.CancellationException){throw c}
             catch(_:Exception){null}
            currentCoroutineContext().ensureActive()
            if(revision!=v163EpgRevision || _ui.value.active!=profile || result==null || result.first.isEmpty())return@launch
            v2113Snapshot=V2113Snapshot(key,++v2113Serial,result.first,result.second)
            val state=_ui.value
            val playing=((state.screen as? Screen.Player)?:state.liveBackgroundPlayer)?.item
            if(playing?.kind==MediaKind.LIVE)ensureEpg(playing,true)
            val visible=(state.items.asSequence()+state.catalogRows.values.asSequence().flatten())
                .filter{it.kind==MediaKind.LIVE && it.id in state.epg && it.id!=playing?.id}
                .distinctBy{it.id}.take(12).toList()
            visible.forEach{ensureEpg(it)}
        }
    }

    private fun v2113Reference(profile:PlaylistProfile,item:MediaEntry):Pair<Long,Pair<V2113EpgPolicy.Source,List<EpgItem>>>? {
        val key=catalogueKey(profile,MediaKind.LIVE)
        val snapshot=v2113Snapshot?.takeIf{it.key==key}?:return null
        val source=if(item.epgId.isBlank() || item.epgId.equals("null",true))
            snapshot.sisters[item.id] else V2113EpgPolicy.source(item,emptyList())
        if(source==null)return null
        val rows=snapshot.rows[source.id].orEmpty()
        val now=System.currentTimeMillis()/1000
        if(rows.none{it.start<=now && now<it.end})return null
        return snapshot.serial to (source to rows)
    }

    private fun v2113AutomationAllowed(profile:PlaylistProfile,item:MediaEntry,now:Long):Boolean {
        val key=v1102GuideKey(profile,item)
        val resolution=v2113Selections[key]
        val reference=v2113Reference(profile,item)
        if(reference!=null && (resolution==null || resolution.serial!=reference.first))return false
        return resolution?.result?.allowsAutomation(now) ?: true
    }

    internal fun v2113ArchiveAllowed(item:MediaEntry,event:EpgItem):Boolean {
        val p=_ui.value.active?:return false
        if(item.sourceProfileId.ifBlank{p.id}!=p.id)return false
        val selection=v2113Selections[v1102GuideKey(p,item)]?:return v2113Reference(p,item)==null
        // Archive URLs must not use a repaired/borrowed or ambiguous time window.
        return !selection.result.borrowed && selection.result.original.any{
            it.title==event.title && it.start==event.start && it.end==event.end
        } && selection.result.allowsAutomation(System.currentTimeMillis()/1000)
    }

    private val v1103DirectGuides =''')
edit(m,'''        V2102ProviderEpg.resolve(guide,v2102ProviderGuides[key].orEmpty(),fallback,now)''','''        v2113Selections[key]?.result?.rows ?: V2102ProviderEpg.resolve(guide,v2102ProviderGuides[key].orEmpty(),fallback,now)''')
edit(m,'        val external=v1102VerifiedGuides[key]\n        val raw=','''        if(!v2113AutomationAllowed(p,item,now))return null
        val external=v1102VerifiedGuides[key]
        val raw=''')
edit(m,'        val now=System.currentTimeMillis()/1000\n        val external=v1102VerifiedGuides[key]','''        val now=System.currentTimeMillis()/1000
        if(!v2113AutomationAllowed(profile,item,now))return null
        val external=v1102VerifiedGuides[key]''')
edit(m,'        val cached=v1102VerifiedGuides[key]\n        if(V2102ProviderEpg.eligible(item) || !V2004EpgDisplay.controls(cached))v1102PlaylistEpg(item,primary)','''        val cached=v1102VerifiedGuides[key]
        v2113ScheduleXml(profile)
        if(v2113Reference(profile,item)!=null || V2102ProviderEpg.eligible(item) ||
            !V2004EpgDisplay.controls(cached))v1102PlaylistEpg(item,primary)''')
edit(m,'        val guide=v1102VerifiedGuides[guideKey]\n        val now=','''        v2113Selections[guideKey]?.let{return it.result.rows}
        val guide=v1102VerifiedGuides[guideKey]
        val now=''')
edit(m,'''        if(v2102CurrentDirect(p,item,state.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)return
        val profileKey''','''        fun needsReference():Boolean {
            val ref=v2113Reference(p,item)?:return false
            val old=v2113Selections[v1102GuideKey(p,item)]
            return old==null || old.serial!=ref.first ||
                android.os.SystemClock.elapsedRealtime()-old.at>=180_000L ||
                V2102ProviderEpg.current(old.result.rows,System.currentTimeMillis()/1000)==null &&
                android.os.SystemClock.elapsedRealtime()-old.at>=60_000L
        }
        if(!needsReference() && v2102CurrentDirect(p,item,state.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)return
        val profileKey''')
edit(m,'''            if (v2102CurrentDirect(p,item,_ui.value.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)
                return@submit true
            val list''','''            val reference=v2113Reference(p,item)
            if(reference!=null && !needsReference())return@submit true
            if(reference!=null && needsReference()) {
                val (source,xml)=reference.second
                val result=withContext(Dispatchers.IO) {
                    currentCoroutineContext().ensureActive()
                    val short=XtreamClient(p).shortEpg(item.id)
                    val now=System.currentTimeMillis()/1000
                    val direct=V163Epg.current(short,now)
                    val currentXml=V163Epg.current(xml,now)
                    val agrees=direct!=null && currentXml!=null && V2113EpgPolicy.matches(direct,currentXml)
                    val full=if(!agrees)
                        EpgParityClient.fullEpg(p,item.id) else emptyList()
                    V2113EpgPolicy.resolve(short,full,xml,source.borrowed,System.currentTimeMillis()/1000)
                }
                currentCoroutineContext().ensureActive()
                if(revision!=v163EpgRevision || _ui.value.active?.let{catalogueKey(it,MediaKind.LIVE)}!=profileKey)return@submit true
                if(result!=null && v2113Snapshot?.serial==reference.first) {
                    val key=v1102GuideKey(p,item)
                    v2113Selections[key]=V2113Selection(reference.first,android.os.SystemClock.elapsedRealtime(),result)
                    v1103DirectGuides.remove(key)
                    v2102ProviderGuides.remove(key)
                    val instant=System.currentTimeMillis()/1000
                    if(result.allowsAutomation(instant)) {
                        v2102RememberProvider(p,item,result.original,instant)
                        V163Epg.current(result.original,instant)?.let{event->
                            v1103DirectGuides[key]=V1102Guide("playlist-trusted",result.original,minOf(event.end,instant+300L))
                            while(v1103DirectGuides.size>32)v1103DirectGuides.remove(v1103DirectGuides.keys.first())
                        }
                    }
                    set{it.copy(epg=it.epg+(item.id to result.rows))}
                    return@submit true
                }
            }
            if (reference==null && v2113Selections[v1102GuideKey(p,item)]!=null) {
                // A reference gap is not evidence that shifted raw timestamps recovered.
                // Keep the prior reference (which may still show NEXT); retry on refresh.
                return@submit false
            }
            if (v2113Selections[v1102GuideKey(p,item)]==null &&
                v2102CurrentDirect(p,item,_ui.value.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)
                return@submit true
            val list''')
edit(main/'data/V166EpgRows.kt','return events.distinctBy { it.start to it.title }.sortedBy { it.start }','return events.distinctBy { Triple(it.start,it.end,it.title) }.sortedBy { it.start }')
p=main/'data/XtreamClient.kt'
# The international overlay already raised the parser bound and limits cached
# display rows; full reconciliation independently uses EpgParityClient.fullEpg.
if '"&stream_id=${enc(streamId)}"), now, limit=8192).filter{it.end>now-3600}.take(256)' in p.read_text():
    assert 'limit=8192' in (main/'data/EpgParityClient.kt').read_text()
else:
    edit(main/'data/XtreamClient.kt','"&stream_id=${enc(streamId)}"), now)\n        }.getOrDefault(emptyList())','"&stream_id=${enc(streamId)}"), now, limit=8192)\n        }.getOrDefault(emptyList())')
edit(main/'ui/ParityScreens.kt','if (replay && profile != null) {','if (replay && profile != null && vm.v2113ArchiveAllowed(channel,event)) {')
edit(main/'ui/ParityScreens.kt','val replay = profile?.let { EpgParityClient.catchupAvailable(it, channel, event) } == true','val replay = vm.v2113ArchiveAllowed(channel,event) && profile?.let { EpgParityClient.catchupAvailable(it, channel, event) } == true')
# Show genuine overlapping programme titles, without synthesizing events.
p=main/'ui/V2102ProviderEpg.kt'
edit(p,'    fun next(events:List<EpgItem>,now:Long):EpgItem? {','''    fun conflictTitle(events:List<EpgItem>,now:Long):String {
        val titles=events.filter{it.start<=now && now<it.end && it.title.isNotBlank()}
            .map{it.title}.distinctBy{title(it)}
        return if(titles.size>1) "EPG: "+titles.take(3).joinToString(" / ") else ""
    }

    fun next(events:List<EpgItem>,now:Long):EpgItem? {''')
edit(main/'ui/V163EpgBanner.kt','return current?.title.orEmpty()','return current?.title ?: V2102ProviderEpg.conflictTitle(events,now)')
p=main/'ui/V163LiveInfo.kt'
if 'else Text(epiText("Keine aktuellen EPG-Daten verfügbar"),' in p.read_text():
    edit(p,'else Text(epiText("Keine aktuellen EPG-Daten verfügbar"),','else Text(V2102ProviderEpg.conflictTitle(events,now).ifBlank{epiText("Keine aktuellen EPG-Daten verfügbar")},')
else:
    edit(p,'else Text("Keine aktuellen EPG-Daten verfügbar",','else Text(V2102ProviderEpg.conflictTitle(events,now).ifBlank{"Keine aktuellen EPG-Daten verfügbar"},')
edit(main/'ui/V1100SimpleUi.kt','Text(current?.title ?: "Keine Programminfo",','Text(current?.title ?: V2102ProviderEpg.conflictTitle(events,now).ifBlank{"Keine Programminfo"},')
# Do not let the generic copy worker propagate corrected or borrowed XML rows.
edit(m,'state.catalogRows, libraryCatalogCache[key]?.rows.orEmpty(), state.epg))','state.catalogRows, libraryCatalogCache[key]?.rows.orEmpty(), state.epg,\n            v2113Selections.keys.filter{it.startsWith(key+"|")}.map{it.removePrefix(key+"|")}.toSet()))')
edit(main/'data/V162SmartEpg.kt','    val guides: Map<String, List<EpgItem>>\n)','    val guides: Map<String, List<EpgItem>>,\n    val protectedIds: Set<String> = emptySet()\n)')
edit(main/'data/V162SmartEpg.kt','        previousBorrowed: Map<String, List<EpgItem>>\n    ): Result','        previousBorrowed: Map<String, List<EpgItem>>,\n        protectedIds: Set<String> = emptySet()\n    ): Result')
edit(main/'data/V162SmartEpg.kt','val sources = members.mapNotNull { direct[it]?.takeIf { epg -> epg.isNotEmpty() } }','val sources = members.filterNot{it in protectedIds}.mapNotNull { direct[it]?.takeIf { epg -> epg.isNotEmpty() } }')
edit(main/'data/V162SmartEpg.kt','if (direct[id].isNullOrEmpty()) {','if (id !in protectedIds && direct[id].isNullOrEmpty()) {')
edit(main/'data/V162SmartEpg.kt','V162SmartEpg.enrich(currentIndex, input.guides, inherited)','V162SmartEpg.enrich(currentIndex, input.guides, inherited, input.protectedIds)')
for name in ['V2113EpgPolicy.kt','V2113XmlFeed.kt']:
    changes[main/'data'/name]=(here/name).read_text()
changes[test/'V2113EpgPolicyTest.kt']=(here/'V2113EpgPolicyTest.kt').read_text()
for p,s in changes.items():
    p.parent.mkdir(parents=True,exist_ok=True); p.write_text(s)
print(f'Applied general EPG draft: {len(changes)} files')
