#!/usr/bin/env python3
"""1.1.3 test overlay: senior home, playlist choice, safe EPG fallback, catalogue search."""
import os,shutil,re
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"])
java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.3 anchor {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"ui/V1100SimpleUi.kt";s=p.read_text()
a=s.index("@Composable\ninternal fun V1100SimpleHome(")
b=s.index("@Composable\ninternal fun V1100Browser(",a)
s=s[:a]+(here/"home.inc").read_text()+"\n"+s[b:]
s=once(s,"onChannels: () -> Unit, entry: MediaEntry? = null, events: List<EpgItem> = emptyList()","onChannels: () -> Unit, entry: MediaEntry? = null, events: List<EpgItem> = emptyList(), onResync: (() -> Unit)? = null")
s=once(s,'            V1100Tile("Weiter ▶", Modifier.weight(1f).height(54.dp), onClick = onNext)','            V1100Tile("Weiter ▶", Modifier.weight(1f).height(54.dp), onClick = onNext)\n            if(onResync!=null)V1100Tile("Neu verbinden",Modifier.weight(1f).height(54.dp),onClick=onResync)')
p.write_text(s)
p=java/"EpiMediaHubApp.kt";s=p.read_text()
s=once(s,"onSettings = { vm.navigate(Screen.Settings) }\n                ) else HomeScreen", "onSettings = { vm.navigate(Screen.Settings) }, playlists = u.playlists, active = u.active, onSelect = vm::selectPlaylist\n                ) else HomeScreen")
p.write_text(s)
p=java/"ui/PlayerScreen.kt";s=p.read_text()
# Only the primary Media3 player owns a local player instance.
a="{ switchLiveBy(1) }, { vm.openLiveChannels(item, episodeList) }, item, u.epg[item.id].orEmpty())"
s=once(s,a,a[:-1]+", { player.stop(); player.prepare(); player.play() })")
p.write_text(s)
p=java/"ui/V1100StreamPolicy.kt";s=p.read_text();p.write_text(once(s,"|HDR10|HDR|BACKUP)","|HDR10|HDR|BACKUP|VIP)"))
p=java/"ui/V1102Match.kt";s=p.read_text()
s=once(s,"|4K|UHD|FHD|HD|SD)","|4K|UHD|FHD|HD|SD|VIP)")
s=once(s,'Normalizer.normalize(t,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace(punctuation," ").trim()','Normalizer.normalize(t,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace("&"," and ").replace(punctuation," ").trim()')
p.write_text(s)
p=java/"ui/V1102EpgClient.kt";s=p.read_text()
s=once(s,'connection.connectTimeout=1800;connection.readTimeout=2200;connection.instanceFollowRedirects=false','connection.connectTimeout=1800;connection.readTimeout=2200;connection.instanceFollowRedirects=false\n                connection.setRequestProperty("User-Agent","EpiMediaHub/1.1.3")\n                connection.setRequestProperty("Accept","application/json")')
s=once(s,"if(external?.verified(now)!=true)return false","if(external==null || !(external.verified(now) || (external.status==\"playlist-trusted\" && external.expires>now)))return false")
p.write_text(s)
shutil.copy2(here/"V1103PlaylistTrust.kt",java/"ui")
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,"    private val v1102VerifiedGuides =","    private val v1103DirectGuides = java.util.concurrent.ConcurrentHashMap<String,V1102Guide>()\n    private val v1102VerifiedGuides =")
s=once(s,'''        return v1102VerifiedGuides[v1102GuideKey(profile,item)]?.takeIf {
            V1102EpgPolicy.safeForOffer(it,System.currentTimeMillis()/1000)
        }''','''        val key=v1102GuideKey(profile,item)
        val now=System.currentTimeMillis()/1000
        val external=v1102VerifiedGuides[key]
        if(external?.status=="conflict")return null
        if(external?.verified(now)==true)return external.takeIf{V1102EpgPolicy.safeForOffer(it,now)}
        if(!V1103PlaylistTrust.enabled(getApplication<Application>(),profile))return null
        if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return null
        return v1103DirectGuides[key]?.takeIf{V1102EpgPolicy.safeForOffer(it,now)}''')
s=once(s,'''                v1102PlaylistEpg(item,priority)
            }
        }
    }

    private fun v1102PlaylistEpg''','''                v1102PlaylistEpg(item,priority)
                if(profile.type==PlaylistType.XTREAM && V1103PlaylistTrust.enabled(getApplication<Application>(),profile)){
                    val direct=try {
                        kotlinx.coroutines.withTimeoutOrNull(6000L){withContext(Dispatchers.IO){
                            currentCoroutineContext().ensureActive()
                            XtreamClient(profile).shortEpg(item.id, requireCurrent=true)
                        }}
                    }catch(c:kotlinx.coroutines.CancellationException){throw c}catch(_:Exception){null}
                    if(v1102RequestedKey==key && _ui.value.active==profile && direct!=null){
                        val instant=System.currentTimeMillis()/1000
                        val event=direct.singleOrNull{it.start<=instant && instant<it.end}
                        if(event!=null){
                            v1103DirectGuides[key]=V1102Guide("playlist-trusted",direct,minOf(event.end,instant+300L))
                            while(v1103DirectGuides.size>32)v1103DirectGuides.remove(v1103DirectGuides.keys.first())
                        }
                    }
                }
            }
        }
    }

    private fun v1102PlaylistEpg''')
s=once(s,"        v1102VerifiedGuides.clear()","        v1102VerifiedGuides.clear()\n        v1103DirectGuides.clear()")
s=once(s,'''            // Existing cached catalogue only; no large cold download during Live-TV.
            val movies=xtreamLibraryCache[catalogueKey(profile,MediaKind.MOVIE)]
            val series=xtreamLibraryCache[catalogueKey(profile,MediaKind.SERIES)]
            val result=kotlinx.coroutines.withTimeoutOrNull(4500L){''','''            val result=kotlinx.coroutines.withTimeoutOrNull(20_000L){''')
s=once(s,'''                        val parent=V1102Match.unique(series.orEmpty().asSequence(),''','''                        val series=xtreamLibrary(profile,MediaKind.SERIES)
                        val parent=V1102Match.unique(series.asSequence(),''')
s=once(s,'''                        val movie=V1102Match.unique(movies.orEmpty().asSequence(),''','''                        val movies=if(profile.type==PlaylistType.XTREAM)xtreamLibrary(profile,MediaKind.MOVIE) else xtreamLibraryCache[catalogueKey(profile,MediaKind.MOVIE)].orEmpty()
                        val movie=V1102Match.unique(movies.asSequence(),''')
p.write_text(s)
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,'        var lastAttempt=""','        var lastAttempt=""\n        var lastAttemptAt=0L')
s=once(s,'            if(attempt==lastAttempt)continue\n            lastAttempt=attempt','            if(attempt==lastAttempt && android.os.SystemClock.elapsedRealtime()-lastAttemptAt<60_000L)continue\n            lastAttempt=attempt\n            lastAttemptAt=android.os.SystemClock.elapsedRealtime()')
p.write_text(s)
test=root/"app/src/test/java/de/epimediahub/app/ui"
shutil.copy2(here/"V1103PolicyTest.kt",test)
p=root/"app/build.gradle.kts";s=once(p.read_text(),"versionCode = 1102","versionCode = 1103");p.write_text(once(s,'versionName = "1.1.2"','versionName = "1.1.3"'))
print("1.1.3 test overlay applied")
