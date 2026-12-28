"""Apply to the verified 2.1.4 source tree; fail closed if an anchor has drifted."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/de/epimediahub/app'
test=root/'app/src/test/java/de/epimediahub/app'
here=Path(__file__).parent
def edit(p,old,new):
    s=p.read_text()
    assert s.count(old)==1,(str(p),old[:150],s.count(old))
    p.write_text(s.replace(old,new))
def between(p,start,end,new):
    s=p.read_text(); assert s.count(start)==1,(p,start)
    a=s.index(start); b=s.index(end,a)
    p.write_text(s[:a]+new+s[b:])
for name,loc in [('V2140ChannelReturn.kt','ui'),('V2140VodStage.kt','ui'),('V2140EpgWindow.kt','data')]:
    (base/loc/name).write_bytes((here/name).read_bytes())
p=base/'data/V2113XmlFeed.kt'
edit(p,'96L * 1024 * 1024','192L * 1024 * 1024')
edit(p,'    private const val MAX_ROWS = 50_000','''    private val dateParser = object : ThreadLocal<SimpleDateFormat>() {
        override fun initialValue() = SimpleDateFormat("yyyyMMddHHmmssZ",Locale.US).apply {
            isLenient = false; timeZone = TimeZone.getTimeZone("UTC")
        }
    }''')
edit(p,'''SimpleDateFormat("yyyyMMddHHmmssZ",Locale.US).apply {
                isLenient = false; timeZone = TimeZone.getTimeZone("UTC")
            }.parse(digits)''','dateParser.get()?.parse(digits)')
edit(p,'        val url = URL(','''        if(wanted.isEmpty())return emptyMap()
        val url = URL(''')
edit(p,'105_000_000_000L','150_000_000_000L')
edit(p,'''        val out = mutableMapOf<String,MutableList<EpgItem>>()
        var total = 0''','''        val window = V2140EpgWindow(wanted,now)''')
between(p,'                val a = time(parser.getAttributeValue(null,"start"))','                val depth = parser.depth','''                val a = if(id in wanted)time(parser.getAttributeValue(null,"start")) else null
                val b = if(id in wanted)time(parser.getAttributeValue(null,"stop")) else null
                val accept = window.accepts(id,a,b)
''')
edit(p,'''                    if(++total > MAX_ROWS) throw java.io.IOException("EPG row limit")
                    out.getOrPut(id){mutableListOf()}.add(EpgItem(name,desc,a!!,b!!))''','''                    window.offer(id,EpgItem(name,desc,a!!,b!!))''')
edit(p,'return out.mapValues { V2113EpgPolicy.distinct(it.value) }','return window.rows()')
p=base/'data/V2113EpgPolicy.kt'
between(p,'        // A proven offset is per channel','        // Overlap is real even on XMLTV.','''        // An exact-ID, explicit-zone provider XMLTV event is a display reference.
        // Never allow conflicting raw windows to obscure it. Trust for archive,
        // sports and automatic VOD still requires exact unchanged raw agreement.
        if (active.size == 1) return Resolution(rows,raw,true)
        val shift = offset(full,rows)
''')
p=base/'MainViewModel.kt'
edit(p,'    private var v2113Serial = 0L','''    private var v2113Serial = 0L
    private val v2140Interested = linkedMapOf<String,MediaEntry>()''')
edit(p,'        v2113Selections.clear()\n    }','        v2113Selections.clear()\n        v2140Interested.clear()\n    }')
edit(p,'''        v2113XmlAttempt=elapsed
        val revision=v163EpgRevision
        val catalogue=libraryCatalogCache[key]?.rows.orEmpty()''','''        val catalogue=libraryCatalogCache[key]?.rows.orEmpty()
        if(catalogue.isEmpty())return // never spend the retry budget before IDs are available
        val revision=v163EpgRevision
        v2113XmlAttempt=elapsed''')
edit(p,'''                    val sisters=V2113EpgPolicy.sisters(all){context.ensureActive()}''','''                    if(ids.isEmpty())return@withContext emptyMap<String,List<EpgItem>>() to emptyMap<String,V2113EpgPolicy.Source>()
                    val sisters=V2113EpgPolicy.sisters(all){context.ensureActive()}''')
between(p,'            if(revision!=v163EpgRevision || _ui.value.active!=profile || result==null','    private fun v2113Reference(','''            if(revision!=v163EpgRevision || _ui.value.active?.let{catalogueKey(it,MediaKind.LIVE)}!=key)return@launch
            if(result==null || result.first.isEmpty()){
                android.util.Log.w("EpiEPG","Provider XMLTV reference unavailable; retained previous guide")
                return@launch
            }
            v2113Snapshot=V2113Snapshot(key,++v2113Serial,result.first,result.second)
            val state=_ui.value
            val playing=((state.screen as? Screen.Player)?:state.liveBackgroundPlayer)?.item
            val visible=(listOfNotNull(playing)+v2140Interested.values.toList().asReversed()+state.items)
                .filter{it.kind==MediaKind.LIVE && it.sourceProfileId.ifBlank{profile.id}==profile.id}
                .distinctBy{it.id}.take(128)
            // Publish reference immediately, including stations whose prior lookup
            // produced no entry. Network cross-checks cannot block display.
            val updates=visible.mapNotNull{item->v2140ReferenceRows(profile,item)?.let{item.id to it}}.toMap()
            if(updates.isNotEmpty())set{it.copy(epg=it.epg+updates)}
            android.util.Log.i("EpiEPG","XMLTV reference IDs="+result.first.size+" visible="+updates.size)
            visible.take(12).forEach{ensureEpg(it,it.id==playing?.id)}
        }
    }

    private fun v2140ReferenceRows(profile:PlaylistProfile,item:MediaEntry):List<EpgItem>? {
        val reference=v2113Reference(profile,item)?:return null
        val key=v1102GuideKey(profile,item)
        val previous=v2113Selections[key]
        if(previous?.serial==reference.first)return previous.result.rows
        val resolution=V2113EpgPolicy.resolve(emptyList(),emptyList(),reference.second.second,
            reference.second.first.borrowed,System.currentTimeMillis()/1000)?:return null
        v2113Selections[key]=V2113Selection(reference.first,0L,resolution)
        return resolution.rows
    }

''')
edit(p,'''        v2113ScheduleXml(profile)
        if(v2113Reference(profile,item)!=null''','''        v2140Interested.remove(item.id)
        v2140Interested[item.id]=item
        while(v2140Interested.size>128)v2140Interested.remove(v2140Interested.keys.first())
        v2113ScheduleXml(profile)
        v2140ReferenceRows(profile,item)?.let{rows->
            if(_ui.value.epg[item.id]!=rows)set{it.copy(epg=it.epg+(item.id to rows))}
        }
        if(v2113Reference(profile,item)!=null''')
edit(p,'return old==null || old.serial!=ref.first ||','return old==null || old.serial!=ref.first || old.at==0L ||')
# Do not use a raw request failure as a reason to clear the reference.
p=base/'ui/V2114RailFocus.kt'
edit(p,'    fun request(id:String) { pending=Request(id,++serial) }','''    var channelPending by mutableStateOf<Request?>(null)
        private set
    var categoryBrowsing = false
    fun request(id:String) { channelPending=null; categoryBrowsing=true; pending=Request(id,++serial) }
    fun requestChannels(id:String) { pending=null; channelPending=Request(id,++serial) }
    fun finishChannels(request:Request) {
        if(channelPending==request){channelPending=null;categoryBrowsing=false}
    }''')
p=base/'ui/V076LiveTv.kt'
edit(p,'modifier = Modifier.weight(1f).fillMaxHeight().v2114Left(rail.takeIf{isTv},selectedCategory?.id.orEmpty())','''modifier = Modifier.weight(1f).fillMaxHeight().v2114Left(rail.takeIf{isTv},selectedCategory?.id.orEmpty()),
            railReturn=rail.takeIf{isTv},categoryId=selectedCategory?.id.orEmpty()''')
edit(p,'modifier = if (selected) Modifier.focusRequester(selectedFocus) else Modifier,','''modifier = (if (selected) Modifier.focusRequester(selectedFocus) else Modifier)
                                .v2140Right(railReturn,category.id),''')
edit(p,'''    onPlay: (MediaEntry) -> Unit,
    modifier: Modifier = Modifier
) {
    key(memoryKey) {
        val state = v111RememberLazyListState(memoryKey)''','''    onPlay: (MediaEntry) -> Unit,
    modifier: Modifier = Modifier,
    railReturn:V2114RailReturn?=null,categoryId:String=""
) {
    key(memoryKey) {
        val state = v111RememberLazyListState(memoryKey)
        val ids=remember(channels){channels.map{it.id}}
        val channelFocus=remember(memoryKey){FocusRequester()}
        val targetId=selectedId.takeIf{it in ids}?:ids.firstOrNull().orEmpty()
        var focusedId by remember(memoryKey){mutableStateOf("")}
        V2140RestoreChannel(railReturn,categoryId,targetId,ids,state,channelFocus){focusedId}''')
edit(p,'''                                scopeKey = focusScope
                            ),
                            onSelected = { onSelected(index, media) },''','''                                scopeKey = focusScope,
                                suppliedRequester=channelFocus.takeIf{media.id==targetId}
                            ).onFocusChanged{f->
                                if(f.isFocused){focusedId=media.id;railReturn?.categoryBrowsing=false}
                                else if(focusedId==media.id)focusedId=""
                            },
                            onSelected = { onSelected(index, media) },''')
p=base/'ui/V1100SimpleUi.kt'
edit(p,'''                            .then(if(c.id==category.id)Modifier.focusRequester(railFocus) else Modifier), onClick = {
                            vm.rememberLibraryCategory(kind, c.id)
                            selected = c.id
                        })''','''                            .then(if(c.id==category.id)Modifier.focusRequester(railFocus) else Modifier)
                            .v2140Right(rail.takeIf{isTv},c.id),
                        onFocus = {
                            rail.categoryBrowsing=true
                            if(selected!=c.id){vm.rememberLibraryCategory(kind,c.id);selected=c.id}
                        }, onClick = {
                            vm.rememberLibraryCategory(kind, c.id)
                            selected = c.id
                        })''')
edit(p,'''        book.position(u.liveBackgroundPlayer?.item?.id ?: vm.browserSelectedId(MediaKind.LIVE, categoryId))
            .coerceAtLeast(0)''','''        book.position(vm.browserSelectedId(MediaKind.LIVE, categoryId)).takeIf{it>=0}
            ?:book.position(u.liveBackgroundPlayer?.item?.id.orEmpty()).coerceAtLeast(0)''')
edit(p,'''    val list = rememberLazyListState(initial)
    LaunchedEffect(book) {''','''    val list = rememberLazyListState(initial)
    val ids=remember(book){rows.map{it.key}}
    var focusedId by remember(book){mutableStateOf("")}
    V2140RestoreChannel(railReturn,categoryId,active?.key.orEmpty(),ids,list,focus){focusedId}
    LaunchedEffect(book) {''')
edit(p,'''        runCatching { focus.requestFocus() }
    }
    LaunchedEffect(active)''','''        if(railReturn?.categoryBrowsing!=true)runCatching { focus.requestFocus() }
    }
    LaunchedEffect(active)''')
edit(p,'''                            .then(if (i == initial) Modifier.focusRequester(focus) else Modifier),
                            entry = row.streams''','''                            .then(if (i == index) Modifier.focusRequester(focus) else Modifier)
                            .onFocusChanged{f->
                                if(f.isFocused){focusedId=row.key;railReturn?.categoryBrowsing=false}
                                else if(focusedId==row.key)focusedId=""
                            },
                            entry = row.streams''')
p=base/'ui/V060CinematicHub.kt'
between(p,'    LaunchedEffect(kind, u.active?.id, newest.size, heroVisible) {','    val hero =','')
edit(p,'''    val largeVod = isTv && (kind == MediaKind.MOVIE || kind == MediaKind.SERIES)''','''    val largeVod = isTv && (kind == MediaKind.MOVIE || kind == MediaKind.SERIES)
    val featuredMode=largeVod && selectedCategoryId.isBlank() && v195Focused==null &&
        v196LastFocused==null && !v195OptionsOpen
    val rotateHero=heroVisible && (!isTv || featuredMode)
    LaunchedEffect(kind,u.active?.id,newest.size,rotateHero) {
        if(heroIndex>=newest.size)heroIndex=0
        while(rotateHero && newest.size>1) {
            delay(4000L)
            heroIndex=(heroIndex+1)%newest.size
        }
    }''')
between(p,'    val inTopBar = largeVod','    Column(Modifier.fillMaxSize().background','''    val section = when (kind) { MediaKind.LIVE -> "LIVE TV"; MediaKind.MOVIE -> "FILME"; else -> "SERIEN" }
    val heading=epiText(section)
''')
edit(p,'''                            selectedCategoryId = ""
                            vm.rememberLibraryCategory(kind, "")''','''                            selectedCategoryId = ""
                            v196LastFocused=null
                            vm.rememberLibraryCategory(kind, "")''')
between(p,'                val v197Height = maxHeight.value.toInt()','                V2005ShelfViewport(','''                val v197Height = maxHeight.value.toInt()
                val stageMode=if(largeVod)V2140VodStagePolicy.mode(maxHeight.value,maxWidth.value)
                    else V2140VodStagePolicy.Mode.COMPACT
                val v197PreviewHeight = when {
                    largeVod -> V2140VodStagePolicy.previewHeight(maxHeight.value,fontScale)
                    isTv -> V2005ShelfLayout.previewHeight(maxHeight.value,V197Layout.previewHeight(v197Height).toFloat(),fontScale)
                    else -> 0f
                }
                V2140VodStage(isTv,stageMode,v197PreviewHeight,V2140VodStagePolicy.sideWidth(maxWidth.value),
                    preview={ previewModifier ->
                        V195LibraryPreview(vm, if (v195OptionsOpen) null else v195Focused,
                            if (featuredMode || v195OptionsOpen) null else v196LastFocused,
                            hero, accent, v195Preferences.value, previewModifier, fullscreenRequest = v198FullscreenRequest,
                            parents = vodParents, stageMode=stageMode, featured=featuredMode && newest.isNotEmpty(),
                            previewEnabled=!v195OptionsOpen)
                    }, shelves={ shelfModifier ->
''')
edit(p,'''                    modifier = Modifier.weight(1f).fillMaxWidth().then(
                        if (isTv)''','''                    modifier = shelfModifier.then(
                        if (isTv)''')
edit(p,'''                }
                }
                }
            }
        }
    }
    }
    if (v195OptionsOpen)''','''                }
                })
                }
            }
        }
    }
    }
    if (v195OptionsOpen)''')
p=base/'ui/V195LibraryPreview.kt'
edit(p,'''    parents: Map<Pair<String, String>, MediaEntry> = emptyMap()
) {''','''    parents: Map<Pair<String, String>, MediaEntry> = emptyMap(),
    stageMode:V2140VodStagePolicy.Mode=V2140VodStagePolicy.Mode.TOP,
    featured:Boolean=false,previewEnabled:Boolean=true
) {''')
edit(p,'''    val allowed = active && !locked''','''    val trailerTarget=(parent?:item)?.takeIf{it.kind==MediaKind.MOVIE || it.kind==MediaKind.SERIES}
    val allowed = previewEnabled && active && !locked''')
between(p,'    LaunchedEffect(selected?.resumeKey, allowed) {','    val lastPosition =','''    LaunchedEffect(selected?.resumeKey, trailerTarget?.resumeKey,allowed) {
        if (selected == null || candidate == null || trailerTarget==null || !allowed) return@LaunchedEffect
        delay(2000)
        vm.ensureDetails(trailerTarget)
        armed = true
    }
    val trailer = if (allowed && candidate != null && item?.resumeKey == candidate.resumeKey && trailerTarget!=null)
        V195TrailerId.from(detail?.trailer.orEmpty()) else null
''')
between(p,'    // Do not clip or apply graphics layers','    if (fullscreen && trailer != null && allowed)', '''    // Retain a stable viewport even while the poster preview is loading.
    BoxWithConstraints(modifier.background(if (LocalV1101SeniorSkin.current) V1100TileBg else Color(0xFF080B10))) {
        if(item!=null && detail!=null) {
            val videoWidth=maxWidth*.50f
            val side=stageMode==V2140VodStagePolicy.Mode.SIDE
            val compact=maxHeight<180.dp
            val metadata=if(locked||detailLocked)epiText("PIN erforderlich") else
                listOf(detail.year,detail.genre,detail.rating.takeIf{it.isNotBlank()}?.let{"★ $it"}.orEmpty())
                    .filter{it.isNotBlank()}.joinToString(" · ")
            val visual:@Composable (Modifier)->Unit={ m->
                BoxWithConstraints(m.background(Color.Black),contentAlignment=Alignment.Center) {
                    if(trailer!=null && maxWidth>=200.dp && maxHeight>=200.dp && inlineAllowed) {
                        key(trailer,settings.sound,candidate?.resumeKey) {
                            V195YouTubePreview(trailer,settings.sound,Modifier.fillMaxSize(),position=lastPosition) {
                                V128MediaArtwork(if(locked)item else detail,Modifier.fillMaxSize(),ContentScale.Fit)
                            }
                        }
                    } else V128MediaArtwork(if(locked)item else detail,Modifier.fillMaxSize(),ContentScale.Fit)
                }
            }
            if(side) {
                Column(Modifier.fillMaxSize()) {
                    Row(Modifier.fillMaxWidth().height(48.dp).padding(horizontal=6.dp),verticalAlignment=Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            if(featured)Text(epiText("Zuletzt hinzugefügt"),color=accent,fontSize=11.sp,maxLines=1)
                            Text(heading,color=Color.White,fontWeight=FontWeight.Bold,fontSize=17.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
                        }
                        if(trailer!=null)TextButton(onClick={fullscreen=true},contentPadding=PaddingValues(3.dp)) {
                            Text("▶ Trailer",color=Color.White,fontSize=14.sp)
                        }
                    }
                    visual(Modifier.weight(1f).fillMaxWidth())
                }
            } else {
                Row(Modifier.fillMaxSize(),verticalAlignment=Alignment.CenterVertically) {
                    Column(Modifier.weight(1f).padding(horizontal=12.dp,vertical=2.dp),verticalArrangement=Arrangement.Center) {
                        if(featured)Text(epiText("Zuletzt hinzugefügt"),color=accent,fontSize=14.sp,maxLines=1)
                        Text(heading,color=Color.White,fontSize=if(compact)20.sp else 24.sp,
                            fontWeight=FontWeight.Black,maxLines=if(compact)1 else 2,overflow=TextOverflow.Ellipsis)
                        if(!compact && metadata.isNotBlank())Text(metadata,color=Color.White.copy(.91f),fontSize=15.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
                        if(!compact && !locked && !detailLocked && detail.plot.isNotBlank())
                            Text(detail.plot,color=Color.White.copy(.92f),fontSize=15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                        if(trailer!=null)TextButton(onClick={fullscreen=true},contentPadding=PaddingValues(horizontal=4.dp,vertical=0.dp)) {
                            Text("▶ Trailer",color=Color.White,fontSize=16.sp,fontWeight=FontWeight.Bold)
                        }
                    }
                    if(!compact)visual(Modifier.width(videoWidth).fillMaxHeight())
                }
            }
        } else Text("Filme & Serien",color=Color.White,fontSize=24.sp,modifier=Modifier.align(Alignment.Center))
    }
''')
p=base/'ui/V2112VodPosterPolicy.kt'
edit(p,'val targetArtwork = listOf(300f, 360f, 420f)[index]','val targetArtwork = listOf(260f, 320f, 380f)[index]')
edit(p,'val titleLines = if (available >= (line * 2 + 100f) * scale) 2 else 1','val titleLines = if (available >= (line * 2 + 182f) * scale) 2 else 1')
# Tests: old "larger than every previous layout" measured against a trailer-less
# screen; now measure the actual stage and preserve complete artwork.
p=test/'ui/V2112VodPosterPolicyTest.kt'
between(p,'    @Test fun completeLargerCardsAtCommonTvSizes()','    @Test fun systemFontScaleAndTrailerSpaceRemainBounded()', '''    @Test fun completeLargerCardsAtCommonTvSizes() {
        for ((host,width) in listOf(284f to 480f,404f to 640f,464f to 734f,644f to 1000f,1004f to 1500f)) {
            val mode=V2140VodStagePolicy.mode(host,width)
            val reserved=if(mode==V2140VodStagePolicy.Mode.SIDE)0f else V2140VodStagePolicy.previewHeight(host,1f)
            val viewport=host-reserved-V2112VodPosterPolicy.safeBottom
            val budget=V2112VodPosterPolicy.posterBudget(viewport,1f)
            for(size in 0..2) {
                val d=V2112VodPosterPolicy.dimensions(size,budget,1f)
                assertEquals(2f/3f,d.width/d.artworkHeight,.001f)
                assertTrue(d.totalHeight+V2112VodPosterPolicy.headerHeight(1f)+2*V2112VodPosterPolicy.rowPadding<=viewport)
                assertTrue(d.width>=100f)
                assertTrue(d.titleLines>=1)
            }
        }
    }
    @Test fun wideDefaultTvUsesBalancedPreviewAndReadablePosters() {
        val host=644f
        assertEquals(V2140VodStagePolicy.Mode.TOP,V2140VodStagePolicy.mode(host,1000f))
        val preview=V2140VodStagePolicy.previewHeight(host,1f)
        assertTrue(preview>=200f)
        val d=V2112VodPosterPolicy.dimensions(1,V2112VodPosterPolicy.posterBudget(host-preview-12f,1f),1f)
        assertTrue(d.width>=100f)
        assertTrue(d.totalHeight<=host-preview-12f)
        assertEquals(V2140VodStagePolicy.Mode.SIDE,V2140VodStagePolicy.mode(404f,640f))
        assertTrue(V2140VodStagePolicy.sideWidth(640f)>=200f)
    }

''')
p=test/'data/V2113EpgPolicyTest.kt'
edit(p,'fun unexplainedConflictingReferenceDoesNotChooseOne()','fun uniqueProviderXmlWinsDisplayOnlyOnRawDisagreement()')
edit(p,'''        val result=V2113EpgPolicy.resolve(raw,emptyList(),xml,false,t+100)!!
        assertNull(V163Epg.current(result.rows,t+100))''','''        val result=V2113EpgPolicy.resolve(raw,emptyList(),xml,false,t+100)!!
        assertEquals("Programme 0",V163Epg.current(result.rows,t+100)?.title)''')
for name,loc in [('V2140EpgWindowTest.kt','data'),('V2140ChannelReturnTest.kt','ui')]:
    (test/loc/name).write_bytes((here/name).read_bytes())
print("2.1.5 overlay applied on verified anchors")
