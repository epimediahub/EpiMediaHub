#!/usr/bin/env python3
"""Source-only overlay. Apply after general EPG and large TV poster drafts."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); here=Path(__file__).resolve().parent
main=root/'app/src/main/java/de/epimediahub/app'; ui=main/'ui'
test=root/'app/src/test/java/de/epimediahub/app/ui'
changes={}
def edit(p,old,new,count=1):
    s=changes.get(p,p.read_text()); n=s.count(old)
    if n!=count: raise SystemExit(f'Unexpected preimage {p.name}: {old[:100]!r}: {n} != {count}')
    changes[p]=s.replace(old,new)
m=main/'MainViewModel.kt'
# Only one player/route: the preview is a retained player in the browser.
edit(m,'    private var v1100Cursor: MediaEntry? = null','    private var v2114PreviewStarted = false\n    private var v1100Cursor: MediaEntry? = null')
edit(m,'private fun v1101Tune(item: MediaEntry, provided: List<MediaEntry>)','private fun v1101Tune(item: MediaEntry, provided: List<MediaEntry>, preview:Boolean=false)')
edit(m,'v1100Manual(item, provided)','v1100Manual(item, provided, preview=preview)')
edit(m,'if (station == null) v1100Manual(item, channels)\n            else v1100Open(book, station)','if (station == null) v1100Manual(item, channels,preview=preview)\n            else v1100Open(book, station,preview)')
edit(m,'        v1100Route = null\n        v1100Lineup = null','        v1100Route = null\n        v2114PreviewStarted = false\n        v1100Lineup = null')
edit(m,'(_ui.value.screen as? Screen.Player)?.tune == route.ticket.generation','((_ui.value.screen as? Screen.Player) ?: _ui.value.liveBackgroundPlayer)?.tune == route.ticket.generation')
edit(m,'    internal fun v1100Open(book: V1100Lineup, station: V1100Lineup.Station) {','''    /** First OK tunes only the selected logical station; second OK enlarges the same player. */
    internal fun v2114Preview(item:MediaEntry,channels:List<MediaEntry>) {
        val state=_ui.value
        if(state.screen!=Screen.Categories(MediaKind.LIVE) || item.kind!=MediaKind.LIVE)return
        if(!authorizeContent(item){v2114Preview(item,channels)})return
        val profile=state.active?.id?:return
        if(item.sourceProfileId.ifBlank{profile}!=profile)return
        val held=state.liveBackgroundPlayer
        if(held!=null && held.item.id==item.id && held.item.sourceProfileId.ifBlank{profile}==profile) {
            v2114FullScreen()
            return
        }
        v1101Tune(item,v186LiveCandidates(item,channels).ifEmpty{listOf(item)},preview=true)
    }

    private fun v2114FullScreen() {
        val playing=V164LiveNavigation.resume(_ui.value)?:return
        if(v2114PreviewStarted)back.addLast(_ui.value.screen)
        v2114PreviewStarted=false
        set{it.copy(screen=playing,liveBackgroundPlayer=null,error="")}
    }

    internal fun v1100Open(book: V1100Lineup, station: V1100Lineup.Station, preview:Boolean=false) {''')
edit(m,'''            back()
            return
        }
        v1100Manual(station.first, book.channels, book, station)''','''            v2114FullScreen()
            return
        }
        v1100Manual(station.first, book.channels, book, station, preview)''')
edit(m,'book: V1100Lineup? = null, station: V1100Lineup.Station? = null) {','book: V1100Lineup? = null, station: V1100Lineup.Station? = null, preview:Boolean=false) {')
edit(m,'v1100Manual(item, channels, book, station) })','v1100Manual(item, channels, book, station, preview) })')
edit(m,'v1100Commit(V1100Route(ticket, book, station, session, attempt), actual, channels, profile)','v1100Commit(V1100Route(ticket, book, station, session, attempt), actual, channels, profile, preview)')
edit(m,'''        profile: PlaylistProfile) {
        if (!v1100Priority.isCurrent(route.ticket)) return''','''        profile: PlaylistProfile, preview:Boolean=false) {
        if (!v1100Priority.isCurrent(route.ticket)) return''')
edit(m,'v1100Commit(route, item, channels, profile) })','v1100Commit(route, item, channels, profile, preview) })')
edit(m,'if (!v1100Priority.isCurrent(route.ticket) || profile !in _ui.value.playlists) return@launch','''if (!v1100Priority.isCurrent(route.ticket) || profile !in _ui.value.playlists) return@launch
            if(preview && (_ui.value.screen!=Screen.Categories(MediaKind.LIVE) || _ui.value.active!=profile))return@launch''')
edit(m,'            if (!wasPlayer && _ui.value.liveBackgroundPlayer == null) back.addLast(_ui.value.screen)','''            val hadPreview=_ui.value.liveBackgroundPlayer!=null
            if (!preview && !wasPlayer && !hadPreview) back.addLast(_ui.value.screen)''')
edit(m,'''            set { it.copy(screen = Screen.Player(target, channels, route.ticket.generation),
                liveBackgroundPlayer = null, loading = false, error = "") }''','''            val playing=Screen.Player(target,channels,route.ticket.generation)
            v2114PreviewStarted=preview && (v2114PreviewStarted || !hadPreview)
            set { it.copy(screen = if(preview) Screen.Categories(MediaKind.LIVE) else playing,
                liveBackgroundPlayer = if(preview) playing else null, loading = false, error = "") }''')
edit(m,'''        val channels = (_ui.value.screen as? Screen.Player)?.episodeList ?: return false
        v1100Commit(V1100Route(ticket, book, station, route.session, next), item, channels, profile)''','''        val state=_ui.value
        val playing=(state.screen as? Screen.Player)?:state.liveBackgroundPlayer?:return false
        v1100Commit(V1100Route(ticket, book, station, route.session, next), item, playing.episodeList, profile,
            preview=state.liveBackgroundPlayer!=null)''')
edit(m,'''        de.epimediahub.app.ui.V164LiveNavigation.resume(_ui.value)?.let { playing ->
            set { it.copy(screen = playing, liveBackgroundPlayer = null, error = "") }
            return
        }''','''        de.epimediahub.app.ui.V164LiveNavigation.resume(_ui.value)?.let {
            if(!v2114PreviewStarted) {
                v2114FullScreen()
                return
            }
            // Back from a preview started in the list exits the browser; it
            // must not force a full-screen channel the user never opened.
            v1100Stop()
            set{state->state.copy(liveBackgroundPlayer=null)}
        }''')
edit(m,'''                item.sourceProfileId.ifBlank { profile } == held.item.sourceProfileId.ifBlank { profile }) {
                back()
                return''','''                item.sourceProfileId.ifBlank { profile } == held.item.sourceProfileId.ifBlank { profile }) {
                v2114FullScreen()
                return''')
# Keep a single slot even when switching from full-screen to thumbnail geometry.
p=ui/'V164LiveBrowser.kt'
edit(p,'import androidx.compose.runtime.Composable','''import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.boundsInWindow''')
edit(p,'''    Box(Modifier.fillMaxSize()) {
        val playing = (screen as? Screen.Player) ?: background
        if (playing != null) player(playing, background != null)''','''    val placement=remember{V2114PreviewPlacement()}
    CompositionLocalProvider(LocalV2114PreviewPlacement provides placement) {
    Box(Modifier.fillMaxSize().onGloballyPositioned{placement.hostOrigin=it.boundsInWindow().topLeft}) {
        val playing = (screen as? Screen.Player) ?: background
        if (playing != null) Box(v2114PlayerPlacement(placement,background!=null)) {
            player(playing, background != null)
        }''')
edit(p,'''            else menuStates.SaveableStateProvider(menuStateKey) { browser() }
        }
    }
}''','''            else menuStates.SaveableStateProvider(menuStateKey) { browser() }
        }
    }
    }
}''')
# Normal mode: category return by id and single-player preview; mobile unchanged.
p=ui/'V076LiveTv.kt'
edit(p,'''            if (wide) {
                V076WideLiveTv(''','''            if (wide) {
                val previewEnabled=isTv && maxHeight>=270.dp
                V076WideLiveTv(''')
edit(p,'''                    onPlay = { channel -> vm.play(channel, channels) },
                    isTv = isTv''','''                    onPlay = { channel ->
                        if(previewEnabled)vm.v2114Preview(channel,channels) else vm.play(channel, channels)
                    },
                    isTv = isTv,
                    previewEnabled=previewEnabled''')
edit(p,'''    onPlay: (MediaEntry) -> Unit,
    isTv: Boolean
) {
    Row(''','''    onPlay: (MediaEntry) -> Unit,
    isTv: Boolean,
    previewEnabled:Boolean=false
) {
    val rail=remember(playlistId){V2114RailReturn()}
    Row(''')
edit(p,'''            onCategory = onCategory,
            modifier = Modifier.width(if (isTv) 220.dp else 205.dp).fillMaxHeight()''','''            onCategory = onCategory,
            modifier = Modifier.width(if (isTv) 220.dp else 205.dp).fillMaxHeight(),
            railReturn=rail.takeIf{isTv}''')
edit(p,'''            onPlay = onPlay,
            modifier = Modifier.weight(1f).fillMaxHeight()''','''            onPlay = onPlay,
            modifier = Modifier.weight(1f).fillMaxHeight().v2114Left(rail.takeIf{isTv},selectedCategory?.id.orEmpty())''')
edit(p,'''            modifier = Modifier.width(if (isTv) 318.dp else 285.dp).fillMaxHeight()''','''            modifier = if(previewEnabled)Modifier.weight(1.05f).fillMaxHeight()
                else Modifier.width(if(isTv)318.dp else 285.dp).fillMaxHeight(),
            showPreview=previewEnabled''')
edit(p,'''    onCategory: (MediaCategory) -> Unit,
    modifier: Modifier = Modifier
) {
    key(memoryKey) {''','''    onCategory: (MediaCategory) -> Unit,
    modifier: Modifier = Modifier,
    railReturn:V2114RailReturn?=null
) {
    key(memoryKey) {''')
edit(p,'''        var initialFocusDone by remember(memoryKey) { mutableStateOf(false) }

        LaunchedEffect(memoryKey, categories.size)''','''        var initialFocusDone by remember(memoryKey) { mutableStateOf(false) }
        V2114RestoreRail(railReturn,selectedId,selectedIndex,railState,selectedFocus)

        LaunchedEffect(memoryKey, categories.size)''')
# Don't reselect/reinitialize the channel when the active category regains focus.
edit(p,'''                        selectedCategoryId = category.id
                        vm.rememberLibraryCategory(MediaKind.LIVE, category.id)
                        selectedChannelId = vm.browserSelectedId(MediaKind.LIVE, category.id)''','''                        if(selectedCategoryId!=category.id) {
                            selectedCategoryId = category.id
                            vm.rememberLibraryCategory(MediaKind.LIVE, category.id)
                            selectedChannelId = vm.browserSelectedId(MediaKind.LIVE, category.id)
                        }''',2)
edit(p,'''    modifier: Modifier = Modifier
) {
    val u by vm.ui.collectAsState()
    val skin =''','''    modifier: Modifier = Modifier,
    showPreview:Boolean=false
) {
    val u by vm.ui.collectAsState()
    val skin =''')
edit(p,'''    V163LiveInfoPanel(channel, channel?.let { u.epg[it.id].orEmpty() }.orEmpty(),
        accent, compact, modifier, mark, skin?.logoUrl.orEmpty(),
        V097PrivateDisplayLabel(skin?.label.orEmpty(), skin?.family == true))''','''    val events=channel?.let{u.epg[it.id].orEmpty()}.orEmpty()
    val label=V097PrivateDisplayLabel(skin?.label.orEmpty(),skin?.family==true)
    if(showPreview) BoxWithConstraints(modifier) {
        val h=minOf(maxHeight*.38f,maxWidth*(9f/16f)-4.dp).coerceAtLeast(64.dp)
        Column(Modifier.fillMaxSize(),verticalArrangement=Arrangement.spacedBy(4.dp)) {
            V2114PreviewFrame(h,channel,u.liveBackgroundPlayer?.item,accent)
            V163LiveInfoPanel(channel,events,accent,false,Modifier.weight(1f).fillMaxWidth(),
                mark,skin?.logoUrl.orEmpty(),label)
        }
    } else V163LiveInfoPanel(channel,events,accent,compact,modifier,
        mark,skin?.logoUrl.orEmpty(),label)''')
# Old remembered item jobs may fire AFTER a user performs explicit rail navigation.
p=ui/'V111MenuMemory.kt'
edit(p,'''            delay(restoreDelayMs)
            runCatching { requester.requestFocus() }''','''            delay(restoreDelayMs)
            if(V111MenuMemory.id(menuKey)==itemId && V111MenuMemory.ownsFocus(menuKey,scopeKey))
                runCatching { requester.requestFocus() }''')
# Senior mode: same explicit rail edge with big focus targets. Preview only on wide TV with room.
p=ui/'V1100SimpleUi.kt'
edit(p,'''    val wide = isTv || screenWidth >= 850
    if (picker && !wide)''','''    val wide = isTv || screenWidth >= 850
    val rail=remember(profile){V2114RailReturn()}
    val previewEnabled=isTv && androidx.compose.ui.platform.LocalConfiguration.current.screenHeightDp>=480
    val categoryIndex=categories.indexOf(category).coerceAtLeast(0)
    val railState=rememberLazyListState(categoryIndex)
    val railFocus=remember(profile){FocusRequester()}
    V2114RestoreRail(rail.takeIf{wide},category.id,categoryIndex,railState,railFocus)
    if (picker && !wide)''')
edit(p,'''        else key(book) { V1100SimpleChannelList(vm, book, category.id, category.name, wide) { picker = true } }''','''        else key(book) { V1100SimpleChannelList(vm, book, category.id, category.name, wide,
            railReturn=rail.takeIf{wide && isTv},previewEnabled=previewEnabled) { picker = true } }''')
edit(p,'''            LazyColumn(Modifier.weight(1f), state = rememberLazyListState(categories.indexOf(category).coerceAtLeast(0)),''','''            LazyColumn(Modifier.weight(1f), state = railState,''')
edit(p,'''                        Modifier.fillMaxWidth().heightIn(min = 52.dp), onClick = {
                            vm.rememberLibraryCategory(kind, c.id)''','''                        Modifier.fillMaxWidth().heightIn(min = 52.dp)
                            .then(if(c.id==category.id)Modifier.focusRequester(railFocus) else Modifier), onClick = {
                            vm.rememberLibraryCategory(kind, c.id)''')
edit(p,'''    categoryId: String, categoryName: String, categoriesVisible: Boolean, onCategories: () -> Unit) {''','''    categoryId: String, categoryName: String, categoriesVisible: Boolean,
    railReturn:V2114RailReturn?=null,previewEnabled:Boolean=false,onCategories: () -> Unit) {''')
edit(p,'''                LazyColumn(modifier, state = list, verticalArrangement = Arrangement.spacedBy(8.dp)) {''','''                LazyColumn(modifier.v2114Left(railReturn,categoryId), state = list,
                    verticalArrangement = Arrangement.spacedBy(8.dp)) {''')
edit(p,'''                                vm.v1100Open(book, row)''','''                                vm.v1100Open(book,row,preview=previewEnabled && wide)''')
# Include the frame as part of the guide and preserve the senior text/buttons.
edit(p,'''                    Column(modifier.clip(RoundedCornerShape(14.dp)).background(V1100TileBg).padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(''','''                    Column(modifier.clip(RoundedCornerShape(14.dp)).background(V1100TileBg).padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        if(previewEnabled && wide)BoxWithConstraints(Modifier.fillMaxWidth().weight(.85f)) {
                            V2114PreviewFrame(minOf((maxHeight-26.dp).coerceAtLeast(48.dp),maxWidth*(9f/16f)-4.dp),
                                active.first,u.liveBackgroundPlayer?.item,V1100Outline,senior=true)
                        }
                        Row(''')
# Adjust remaining vertical area: in preview mode there is no decorative spacer.
edit(p,'''                        Spacer(Modifier.weight(1f))
                        if (!locked) V1100Tile''','''                        if(!previewEnabled || !wide)Spacer(Modifier.weight(1f))
                        if (!locked) V1100Tile''')
# VOD categories and shelf origin. Left only leaves a horizontal shelf at its first card.
p=ui/'V060CinematicHub.kt'
edit(p,'''    var selectedCategoryId by remember(kind, u.active?.id) { mutableStateOf(vm.rememberedLibraryCategory(kind)) }''','''    var selectedCategoryId by remember(kind, u.active?.id) { mutableStateOf(vm.rememberedLibraryCategory(kind)) }
    val railReturn=remember(kind,u.active?.id){V2114RailReturn()}
    val railScope="cinematic:"+kind.name
    val railMemory="cinematic-categories:"+u.active?.id.orEmpty()+":"+kind.name
    fun focusedShelf(id:String) {
        if(isTv && selectedCategoryId!=id) {
            selectedCategoryId=id
            vm.rememberLibraryCategory(kind,id)
        }
    }''')
edit(p,'''                        selectedId = selectedCategoryId,
                        accent = accent,
                        showContinue = continueItems.isNotEmpty(),''','''                        selectedId = selectedCategoryId,
                        accent = accent,
                        showContinue = continueItems.isNotEmpty(),
                        railReturn=railReturn,
                        memoryKey=railMemory,
                        focusScope=railScope,''')
edit(p,'''                            selectedCategoryId = "__continue__"
                            // Hero''','''                            selectedCategoryId = "__continue__"
                            vm.rememberLibraryCategory(kind,"__continue__")
                            // Hero''')
edit(p,'''                                isTv,
                                onMore = {
                                    vm.switchLibraryCategory(
                                        kind,
                                        MediaCategory("__recently_added__", "Zuletzt hinzugefügt")''','''                                isTv,
                                railReturn=railReturn.takeIf{isTv},
                                categoryId="__recently_added__",
                                onShelfFocus={focusedShelf("__recently_added__")},
                                onMore = {
                                    vm.switchLibraryCategory(
                                        kind,
                                        MediaCategory("__recently_added__", "Zuletzt hinzugefügt")''')
edit(p,'''                                isTv,
                                onMore = { vm.navigate(Screen.ContinueWatching) },''','''                                isTv,
                                railReturn=railReturn.takeIf{isTv},categoryId="__continue__",
                                onShelfFocus={focusedShelf("__continue__")},
                                onMore = { vm.navigate(Screen.ContinueWatching) },''')
edit(p,'''V060PosterRow("ZULETZT GESEHEN", recent, accent, isTv, onMore = { vm.navigate(Screen.RecentlyWatched) })''','''V060PosterRow("ZULETZT GESEHEN", recent, accent, isTv,
                            railReturn=railReturn.takeIf{isTv},categoryId="",onShelfFocus={focusedShelf("")},
                            onMore = { vm.navigate(Screen.RecentlyWatched) })''')
edit(p,'''V060PosterRow(category.name.uppercase(), entries, accent, isTv, onMore = openCategory)''','''V060PosterRow(category.name.uppercase(), entries, accent, isTv,
                            railReturn=railReturn.takeIf{isTv},categoryId=category.id,
                            onShelfFocus={focusedShelf(category.id)},onMore = openCategory)''')
edit(p,'''    showContinue: Boolean = false,
    onContinue: () -> Unit = {}
) {''','''    showContinue: Boolean = false,
    onContinue: () -> Unit = {},
    railReturn:V2114RailReturn?=null,
    memoryKey:String="cinematic-categories",
    focusScope:String=memoryKey
) {''')
edit(p,'''    val railState = rememberLazyListState()
    val selectedFocus = remember(categories.size) { FocusRequester() }
    var initialFocusDone by remember { mutableStateOf(false) }
    val selectedIndex = if (selectedId.isBlank()) 0 else {
        val index = categories.indexOfFirst { it.id == selectedId }
        if (index >= 0) index + 1 else 0
    }

    LaunchedEffect(categories.size) {
        if (categories.isNotEmpty() && !initialFocusDone) {''','''    val railState = v111RememberLazyListState(memoryKey)
    val selectedFocus = remember(memoryKey) { FocusRequester() }
    var initialFocusDone by remember(memoryKey) { mutableStateOf(false) }
    val selectedIndex=V2114RailIndex.vod(categories.map{it.id},selectedId,showContinue)
    V2114RestoreRail(railReturn,selectedId,selectedIndex,railState,selectedFocus)
    fun railModifier(id:String,index:Int):Modifier =
        (if(selectedIndex==index)Modifier.focusRequester(selectedFocus) else Modifier)
            .onFocusChanged{if(it.isFocused)V111MenuMemory.rememberFocus(memoryKey,index,id.ifBlank{"__overview__"},focusScope)}
    LaunchedEffect(categories.size) {
        if (categories.isNotEmpty() && !initialFocusDone && V111MenuMemory.ownsFocus(memoryKey,focusScope)) {''')
edit(p,'''                    modifier = if (selectedId.isBlank()) Modifier.focusRequester(selectedFocus) else Modifier,''','''                    modifier = railModifier("",0),''')
edit(p,'''                        modifier = if (selectedId == "__continue__") Modifier.focusRequester(selectedFocus) else Modifier,''','''                        modifier = railModifier("__continue__",1),''')
edit(p,'''                    modifier = if (selected) Modifier.focusRequester(selectedFocus) else Modifier,''','''                    modifier = railModifier(category.id,index+1+(if(showContinue)1 else 0)),''')
edit(p,'''    infoByKey: Map<String, String> = emptyMap(),
    onItem: (MediaEntry) -> Unit''','''    infoByKey: Map<String, String> = emptyMap(),
    railReturn:V2114RailReturn?=null,
    categoryId:String="",
    onShelfFocus:()->Unit={},
    onItem: (MediaEntry) -> Unit''')
edit(p,'''            .onFocusChanged { rowFocused = it.hasFocus }.focusGroup()''','''            .onFocusChanged {
                if(it.hasFocus && !rowFocused)onShelfFocus()
                rowFocused=it.hasFocus
            }.focusGroup()''')
edit(p,'''                    rememberedFocus = v111RememberFocus(rowKey, item.resumeKey, index, isTv, scopeKey = "cinematic:" + (if (item.kind == MediaKind.EPISODE) MediaKind.SERIES.name else item.kind.name))''','''                    rememberedFocus = v111RememberFocus(rowKey, item.resumeKey, index, isTv, scopeKey = "cinematic:" + (if (item.kind == MediaKind.EPISODE) MediaKind.SERIES.name else item.kind.name))
                        .then(if(index==0)Modifier.v2114Left(railReturn,categoryId) else Modifier)''')
# The shelf heading action is another left edge, not a geometrical category match.
edit(p,'''            if (onMore != null) TextButton(onClick = onMore,
            modifier = Modifier.v114FocusRing()''','''            if (onMore != null) TextButton(onClick = onMore,
            modifier = Modifier.v2114Left(railReturn,categoryId).v114FocusRing()''')
# Keep the embedded VLC native view out of remote-control focus traversal.
p=ui/'V088VlcVideo.kt'
edit(p,'''                VLCVideoLayout(viewContext).also { layout ->
                    // Attach before play;''','''                VLCVideoLayout(viewContext).also { layout ->
                    layout.isFocusable=false
                    layout.isFocusableInTouchMode=false
                    layout.descendantFocusability=android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS
                    // Attach before play;''')
# Full-category movie/series list and legacy Live list use active category, not nearest row.
p=ui/'Screens.kt'
edit(p,'''    val memoryKey = "library:" + u.active?.id.orEmpty() + ":" + kind.name + ":" + cat.id
    BackHandler''','''    val memoryKey = "library:" + u.active?.id.orEmpty() + ":" + kind.name + ":" + cat.id
    val railReturn=remember(memoryKey){V2114RailReturn()}
    BackHandler''')
edit(p,'''LibrarySideBar(vm,kind,cat,accent,Modifier.width(if(kind==MediaKind.LIVE)230.dp else 265.dp).fillMaxHeight())
                Surface(Modifier.weight(1f).fillMaxHeight(),''','''LibrarySideBar(vm,kind,cat,accent,Modifier.width(if(kind==MediaKind.LIVE)230.dp else 265.dp).fillMaxHeight(),railReturn)
                Surface(Modifier.weight(1f).fillMaxHeight().v2114Left(railReturn,cat.id),''')
edit(p,'''private fun LibrarySideBar(vm:MainViewModel,kind:MediaKind,cat:MediaCategory,accent:Color,modifier:Modifier=Modifier){
    val u by vm.ui.collectAsState()''','''private fun LibrarySideBar(vm:MainViewModel,kind:MediaKind,cat:MediaCategory,accent:Color,modifier:Modifier=Modifier,
    railReturn:V2114RailReturn?=null){
    val u by vm.ui.collectAsState()
    val selectedIndex=u.categories.indexOfFirst{it.id==cat.id}
    val state=rememberLazyListState()
    val focus=remember{FocusRequester()}
    V2114RestoreRail(railReturn,cat.id,if(selectedIndex>=0)selectedIndex+3 else -1,state,focus)''')
edit(p,'''        LazyColumn(Modifier.fillMaxSize().padding(9.dp),verticalArrangement=Arrangement.spacedBy(5.dp)){''','''        LazyColumn(Modifier.fillMaxSize().padding(9.dp),state=state,verticalArrangement=Arrangement.spacedBy(5.dp)){''')
edit(p,'''            items(u.categories,key={it.id}){c->SideBarRow(c.name,c.id==cat.id,accent,Icons.Default.Folder){if(c.id!=cat.id)vm.switchLibraryCategory(kind,c)}}''','''            items(u.categories,key={it.id}){c->SideBarRow(c.name,c.id==cat.id,accent,Icons.Default.Folder,
                modifier=if(c.id==cat.id)Modifier.focusRequester(focus) else Modifier){if(c.id!=cat.id)vm.switchLibraryCategory(kind,c)}}''')
edit(p,'''private fun SideBarRow(title:String,selected:Boolean,accent:Color,icon:androidx.compose.ui.graphics.vector.ImageVector,onClick:()->Unit){''','''private fun SideBarRow(title:String,selected:Boolean,accent:Color,icon:androidx.compose.ui.graphics.vector.ImageVector,
    modifier:Modifier=Modifier,onClick:()->Unit){''')
edit(p,'''    Row(Modifier.fillMaxWidth().onFocusChanged{focused=it.isFocused}.background(if(selected||focused)''','''    Row(modifier.fillMaxWidth().onFocusChanged{focused=it.isFocused}.background(if(selected||focused)''')
# Add all five-language hints via existing catalog, not new locale state.
catalog=root/'app/src/main/assets/epi_ui_translations.tsv'
if catalog.exists():
    content=catalog.read_text()
    for line in (here/'preview-translations.tsv').read_text().splitlines():
        k=line.split('\t',1)[0]
        if any(row.split('\t',1)[0]==k for row in content.splitlines()):
            raise SystemExit('Existing translation key (review first): '+k)
        content=content.rstrip()+'\n'+line+'\n'
    changes[catalog]=content
else:
    print('NOTE: translation catalog not present in isolated source; full integration requires it.')
for name in ['V2114RailFocus.kt','V2114LivePreview.kt']:
    changes[ui/name]=(here/name).read_text()
changes[test/'V2114NavigationTest.kt']=(here/'V2114NavigationTest.kt').read_text()
for p,s in changes.items():
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
print(f'Applied live preview/navigation source draft: {len(changes)} files')
