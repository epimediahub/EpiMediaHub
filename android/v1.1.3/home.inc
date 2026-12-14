@Composable
private fun V1103HomeTile(label:String, subtitle:String, modifier:Modifier, icon:Int?=null, glyph:String="",
    active:Boolean=false, onClick:()->Unit) {
    var focused by remember { mutableStateOf(false) }
    val shape=RoundedCornerShape(16.dp)
    val compact=androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp<600
    Row(modifier.clip(shape).background(androidx.compose.ui.graphics.Brush.linearGradient(
        if(focused) listOf(Color(0xFF25547C),Color(0xFF1D344E))
        else if(active) listOf(Color(0xFF173C55),Color(0xFF17283D))
        else listOf(Color(0xFF203047),Color(0xFF142133))))
        .border(if(focused)3.dp else 1.dp,if(focused)Color(0xFF88E0FF) else Color(0xFF35465A),shape)
        .onFocusChanged{focused=it.isFocused}.clickable(onClick=onClick)
        .padding(horizontal=if(compact)12.dp else 20.dp,vertical=8.dp),
        verticalAlignment=Alignment.CenterVertically) {
        if(icon!=null) Image(painterResource(icon),null,Modifier.size(if(compact)35.dp else 54.dp),contentScale=ContentScale.Fit)
        else Text(glyph,color=Color(0xFF91DDF9),fontSize=if(compact)30.sp else 44.sp)
        Spacer(Modifier.width(if(compact)10.dp else 18.dp))
        Column(Modifier.weight(1f)) {
            Text(label,color=Color.White,fontSize=if(compact)21.sp else 28.sp,fontWeight=FontWeight.Bold,maxLines=1,overflow=TextOverflow.Ellipsis)
            if(subtitle.isNotBlank()) Text(subtitle,color=Color(0xFFC1D2E5),fontSize=if(compact)13.sp else 17.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}

private fun v1103ExpiryColor(expiry:de.epimediahub.app.data.V132PlaylistExpiry,now:Long):Color {
    val end=expiry.untilMs
    return when {
        expiry.unlimited -> Color(0xFF91E5B2)
        end==null -> Color(0xFFC1D2E5)
        end<=now -> Color(0xFFFFAAA4)
        end-now<=7*86400000L -> Color(0xFFFFC875)
        else -> Color(0xFF91E5B2)
    }
}
private fun v1103ExpiryLabel(expiry:de.epimediahub.app.data.V132PlaylistExpiry,now:Long):String {
    val days=expiry.untilMs?.let{(it-now+86399999L)/86400000L}
    return expiry.label(Locale.GERMAN,now)+if(days!=null && expiry.untilMs!!>now) " · noch $days Tage" else ""
}
@Composable
internal fun V1100SimpleHome(
    onLive: () -> Unit, onMovies: () -> Unit, onSeries: () -> Unit,
    onFavorites: () -> Unit, onContinue: () -> Unit, onSettings: () -> Unit,
    playlists:List<de.epimediahub.app.model.PlaylistProfile> = emptyList(),
    active:de.epimediahub.app.model.PlaylistProfile? = null,
    onSelect:(String)->Unit = {}
) {
    val compact=androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp<600
    var last by rememberSaveable { mutableIntStateOf(0) }
    val first=remember{FocusRequester()}
    fun target(i:Int)=if(i==last)Modifier.focusRequester(first) else Modifier
    var chooser by remember { mutableStateOf(false) }
    LaunchedEffect(chooser){if(!chooser){withFrameNanos{};runCatching{first.requestFocus()}}}
    val context=LocalContext.current
    var weather by remember{mutableStateOf<V070WeatherSnapshot?>(V070WeatherClient.cached(context))}
    LaunchedEffect(context){while(true){weather=V070WeatherClient.refresh(context);delay(15*60*1000L)}}
    val now=v1101Clock()
    val expiry=v132RememberPlaylistExpiry(active,now*1000L)
    val repo=remember(context){de.epimediahub.app.data.V132PlaylistExpiryRepository(context)}
    var statuses by remember(playlists){mutableStateOf(playlists.associate{it.id to repo.cached(it)})}
    LaunchedEffect(chooser,playlists){
        if(chooser)for(p in playlists){statuses=statuses+(p.id to repo.refresh(p,now*1000L))}
    }
    var trusted by remember(active){mutableStateOf(active?.let{V1103PlaylistTrust.enabled(context,it)}==true)}
    if(chooser)AlertDialog(onDismissRequest={chooser=false},containerColor=Color(0xFF101D2D),
        title={Text("Playlist wechseln",color=Color.White,fontSize=25.sp,fontWeight=FontWeight.Bold)},
        text={
            Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                val chosen=remember{FocusRequester()}
                LazyColumn(Modifier.heightIn(max=280.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                    itemsIndexed(playlists,key={_,p->p.id}){i,p->
                        val status=statuses[p.id]?:de.epimediahub.app.data.V132PlaylistExpiry()
                        val selected=p.id==active?.id
                        V1103HomeTile((if(selected)"✓  " else "")+p.name,v1103ExpiryLabel(status,now*1000L),
                            Modifier.fillMaxWidth().height(73.dp).then(if(selected || (active==null && i==0))Modifier.focusRequester(chosen) else Modifier),
                            glyph="▤",active=selected,onClick={chooser=false;if(!selected)onSelect(p.id)})
                    }
                }
                LaunchedEffect(Unit){withFrameNanos{};runCatching{chosen.requestFocus()}}
                if(active!=null)TextButton(onClick={
                    active?.let{V1103PlaylistTrust.set(context,it,!trusted);trusted=!trusted}
                }){Text("Playlist-EPG für On Demand: "+if(trusted)"Ein" else "Aus",color=Color(0xFF9CDFFF),fontSize=17.sp)}
            }
        },confirmButton={TextButton(onClick={chooser=false}){Text("Schließen",color=Color(0xFF9CDFFF))}})
    Column(Modifier.fillMaxSize().background(androidx.compose.ui.graphics.Brush.verticalGradient(
        listOf(Color(0xFF091421),Color(0xFF101E31),Color(0xFF0B1624))))
        .padding(horizontal=if(compact)12.dp else 28.dp,vertical=12.dp),
        verticalArrangement=Arrangement.spacedBy(if(compact)8.dp else 11.dp)) {
        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
            Image(painterResource(R.drawable.brand_header),"EpiMediaHub",Modifier.weight(1f).widthIn(max=240.dp).height(46.dp),contentScale=ContentScale.Fit,alignment=Alignment.CenterStart)
            if(!compact){V1101HomeStatus(now,weather);Spacer(Modifier.width(20.dp))}
            V1103HomeTile("Einstellungen","",Modifier.width(if(compact)145.dp else 260.dp).height(50.dp).then(target(5)),
                R.drawable.icon_settings,onClick={last=5;onSettings()})
        }
        if(compact)V1101HomeStatus(now,weather)
        var pf by remember { mutableStateOf(false) }
        val shape=RoundedCornerShape(13.dp)
        Row(Modifier.fillMaxWidth().height(if(compact)68.dp else 72.dp).then(target(6)).clip(shape)
            .background(if(pf)Color(0xFF24445F) else Color(0xFF182A3E))
            .border(if(pf)3.dp else 1.dp,if(pf)Color(0xFF88E0FF) else Color(0xFF344A62),shape)
            .onFocusChanged{pf=it.isFocused}.clickable{last=6;chooser=true}.padding(horizontal=16.dp),
            verticalAlignment=Alignment.CenterVertically){
            Column(Modifier.weight(1f)){
                Text("AKTIVE PLAYLIST  ·  "+(active?.name?:"Keine Playlist"),color=Color.White,fontSize=if(compact)17.sp else 22.sp,fontWeight=FontWeight.Bold,maxLines=1,overflow=TextOverflow.Ellipsis)
                Text(v1103ExpiryLabel(expiry,now*1000L),color=v1103ExpiryColor(expiry,now*1000L),fontSize=if(compact)13.sp else 16.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
            Text(if(compact)"▾" else "Wechseln  ▾",color=Color(0xFF9CDFFF),fontSize=if(compact)23.sp else 20.sp,fontWeight=FontWeight.Bold)
        }
        Row(Modifier.fillMaxWidth().weight(1f),horizontalArrangement=Arrangement.spacedBy(11.dp)){
            V1103HomeTile("Live-TV","Fernsehen",Modifier.weight(1f).fillMaxHeight().then(target(0)),R.drawable.icon_live,active=true,onClick={last=0;onLive()})
            V1103HomeTile("Filme","Videothek",Modifier.weight(1f).fillMaxHeight().then(target(1)),R.drawable.icon_movies,onClick={last=1;onMovies()})
        }
        Row(Modifier.fillMaxWidth().weight(1f),horizontalArrangement=Arrangement.spacedBy(11.dp)){
            V1103HomeTile("Serien","Alle Folgen",Modifier.weight(1f).fillMaxHeight().then(target(2)),R.drawable.icon_series,onClick={last=2;onSeries()})
            V1103HomeTile("Favoriten","Meine Sender",Modifier.weight(1f).fillMaxHeight().then(target(3)),glyph="★",onClick={last=3;onFavorites()})
        }
        V1103HomeTile("Zuletzt angesehen","",Modifier.fillMaxWidth().height(52.dp).then(target(4)),glyph="↺",onClick={last=4;onContinue()})
    }
}
