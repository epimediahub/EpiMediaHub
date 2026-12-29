#!/usr/bin/env python3
"""Country-qualified guide identity; never reuse an ambiguous German/Italian label."""
from pathlib import Path
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
tests=project/"app/src/test/java/de/epimediahub/app/ui"
def edit(path,old,new):
    p=root/path;s=p.read_text()
    if s.count(old)!=1:raise SystemExit(f"Unexpected anchor {path}: {old[:90]!r}")
    p.write_text(s.replace(old,new,1))

edit("ui/V2002EfeIdentity.kt",'''    fun epgKey(id:String,name:String):Pair<String,String> {
        val display=V1100StationGrouping.displayName(name)
        val sky=wowSky.matchEntire(display)?.groupValues?.get(1)
        return if(sky!=null) "" to sky.take(160)
            else id.take(160) to display.take(160)
    }''',r'''    private val action=Regex("""(?i)^Sky\s+(?:Cinema\s+)?Action$""")
    private val qualifiedAction=Regex("""(?i)^(?:DEU|DE|GER)(?:\s+|\s*[-:|]\s*)(?:WOW\s+)?Sky\s+(?:Cinema\s+)?Action$""")
    fun epgKey(id:String,name:String,country:String?=null):Pair<String,String> {
        val display=V1100StationGrouping.displayName(name)
        val sky=wowSky.matchEntire(display)?.groupValues?.get(1)
        // Keep the country in every EPG query; never turn a DE Sky label
        // into an ambiguous unqualified Italian/German station name.
        if(qualifiedAction.matches(display) ||
            country=="DE" && action.matches(display))return "" to "DE Sky Cinema Action"
        if(sky!=null)return "" to ("DE "+sky).take(160)
        return id.take(160) to display.take(160)
    }''')
edit("ui/V2000Language.kt",'''    internal fun categoryLanguage(category:String):String? = stationCode(category)''','''    internal fun categoryLanguage(category:String):String? = stationCode(category)
    internal fun stationLanguage(station:String):String? = stationCode(station)''')
edit("ui/V1102EpgClient.kt",'''    suspend fun lookup(item:MediaEntry):V1102Guide?=withContext(Dispatchers.IO){''','''    suspend fun lookup(item:MediaEntry,country:String?=null):V1102Guide?=withContext(Dispatchers.IO){''')
edit("ui/V1102EpgClient.kt",'''            val key=V2002EfeIdentity.epgKey(item.epgId,item.name)''','''            val key=V2002EfeIdentity.epgKey(item.epgId,item.name,country)''')
edit("MainViewModel.kt",'''            val result=try {
                kotlinx.coroutines.withTimeoutOrNull(4500L){ V1102EpgClient.lookup(item) }''','''            val category=_ui.value.categories.firstOrNull{it.id==item.categoryId}?.name.orEmpty()
            val explicitCountry=V2003EpgCountry.resolve(item.name,category,
                V2003EpgCountry.get(getApplication<Application>(),profile))
            val result=try {
                kotlinx.coroutines.withTimeoutOrNull(4500L){ V1102EpgClient.lookup(item,explicitCountry) }''')
edit("MainViewModel.kt",'''    private fun v1102GuideKey(profile: PlaylistProfile, item: MediaEntry) =''','''    // Called only from the playlist-specific settings row. A new country
    // must not inherit a verified guide or in-flight request of the old one.
    internal fun v2003SetEpgCountry(profile:PlaylistProfile,country:String) {
        if(profile !in _ui.value.playlists)return
        val app=getApplication<Application>()
        if(V2003EpgCountry.get(app,profile)==country)return
        V2003EpgCountry.set(app,profile,country)
        if(_ui.value.active==profile){
            v1102EpgJob?.cancel()
            v1102RequestedKey=""
            v1102LastRequest=0L
            v1102VerifiedGuides.clear()
            v1103DirectGuides.clear()
            v1102FallbackGuides.clear()
            v163EpgRevision++
            v163EpgQueue.clear()
            set{it.copy(epg=emptyMap())}
        }
    }

    private fun v1102GuideKey(profile: PlaylistProfile, item: MediaEntry) =''')

edit("ui/V1107SmartFunctionsDialog.kt",'''    smart:Boolean,sport:Boolean,demand:Boolean,
    onStream:()->Unit,onSport:()->Unit,onDemand:()->Unit,onRefresh:()->Unit,onClose:()->Unit''','''    smart:Boolean,sport:Boolean,demand:Boolean,
    epgCountry:String?,epgPlaylist:String,onEpgCountry:()->Unit,
    onStream:()->Unit,onSport:()->Unit,onDemand:()->Unit,onRefresh:()->Unit,onClose:()->Unit''')
edit("ui/V1107SmartFunctionsDialog.kt",'''                Text("Smart On Demand · Diagnose",''','''                if(epgCountry!=null) V1107SmartRow(
                    "EPG-Land · "+epgPlaylist,
                    "Für bekannte EPG-Zuordnungen ohne Länderkennung: "+V2003EpgCountry.label(epgCountry),
                    null,onEpgCountry)
                Text("Smart On Demand · Diagnose",''')
edit("ui/Screens.kt",'''    val modeContext = androidx.compose.ui.platform.LocalContext.current
    val memoryKey = "settings-1.1.7"''','''    val modeContext = androidx.compose.ui.platform.LocalContext.current
    val epgProfile=u.active
    var epgCountry by remember(epgProfile){
        mutableStateOf(epgProfile?.let{V2003EpgCountry.get(modeContext,it)})
    }
    val memoryKey = "settings-1.1.7"''')
edit("ui/Screens.kt",'''        smart = smart, sport = sport, demand = ondemand,
        onStream''','''        smart = smart, sport = sport, demand = ondemand,
        epgCountry=epgCountry,epgPlaylist=epgProfile?.name.orEmpty(),
        onEpgCountry={
            epgProfile?.let{profile->
                val next=V2003EpgCountry.next(epgCountry?:V2003EpgCountry.AUTO)
                vm.v2003SetEpgCountry(profile,next)
                epgCountry=next
            }
        },
        onStream''')
dest=root/"ui/V2003EpgCountry.kt"
assert not dest.exists()
dest.write_text('''package de.epimediahub.app.ui

import android.content.Context
import de.epimediahub.app.model.PlaylistProfile
import de.epimediahub.app.data.V132PlaylistExpiryRepository

/** An explicit per-playlist fallback, never inferred from the device locale. */
internal object V2003EpgCountry {
    const val AUTO="AUTO"
    private val options=listOf(AUTO,"DE","IT","TR","PL","ES","PT","AL","XK","GR","EN")
    private val names=mapOf(AUTO to "Automatisch","DE" to "Deutschland","IT" to "Italien",
        "TR" to "Türkei","PL" to "Polen","ES" to "Spanien","PT" to "Portugal",
        "AL" to "Albanien","XK" to "Kosovo","GR" to "Griechenland","EN" to "Englisch")
    fun label(value:String)=names[value]?:names.getValue(AUTO)
    fun next(value:String)=options[(options.indexOf(value).coerceAtLeast(0)+1)%options.size]
    private fun prefs(c:Context)=c.applicationContext.getSharedPreferences("epi_epg_country_v2003",Context.MODE_PRIVATE)
    fun get(c:Context,p:PlaylistProfile):String=
        prefs(c).getString(V132PlaylistExpiryRepository.identity(p),AUTO)
            ?.takeIf{it in options}?:AUTO
    fun set(c:Context,p:PlaylistProfile,value:String) {
        require(value in options)
        prefs(c).edit().putString(V132PlaylistExpiryRepository.identity(p),value).apply()
    }
    fun resolve(station:String,category:String,configured:String):String? =
        V2000Language.stationLanguage(station)?:V2000Language.categoryLanguage(category)
        ?:configured.takeIf{it in options && it!=AUTO}
}
''')
p=tests/"V2002EfeIdentityTest.kt"
s=p.read_text()
s=s.replace('"" to "Sky Cinema Premiere"','"" to "DE Sky Cinema Premiere"').replace('"" to "Sky Cinema Action +1"','"" to "DE Sky Cinema Action +1"')
p.write_text(s)
t=tests/"V2003EpgCountryTest.kt"
assert not t.exists()
t.write_text('''package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test

class V2003EpgCountryTest {
    @Test fun germanActionQualifiedExactly() {
        assertEquals("" to "DE Sky Cinema Action",
            V2002EfeIdentity.epgKey("wrong","DE WOW Sky Cinema Action HD"))
        assertEquals("" to "DE Sky Cinema Action",
            V2002EfeIdentity.epgKey("wrong","Sky Cinema Action FHD","DE"))
        assertEquals("" to "DE Sky Cinema Action",
            V2002EfeIdentity.epgKey("wrong","DE: Sky Action"))
    }
    @Test fun noGuessForAmbiguousOrForeignOrTimeShift() {
        assertEquals("id" to "Sky Cinema Action",
            V2002EfeIdentity.epgKey("id","Sky Cinema Action"))
        assertEquals("id" to "Sky Cinema Action",
            V2002EfeIdentity.epgKey("id","Sky Cinema Action","IT"))
        assertEquals("id" to "Sky Cinema Action +1",
            V2002EfeIdentity.epgKey("id","Sky Cinema Action +1","DE"))
        assertEquals("id" to "Sky Cinema Premiere",
            V2002EfeIdentity.epgKey("id","Sky Cinema Premiere","DE"))
    }
    @Test fun onlyExplicitCountryOrPlaylistChoice() {
        assertNull(V2003EpgCountry.resolve("Sky Cinema Action","","AUTO"))
        assertEquals("DE",V2003EpgCountry.resolve("Sky Cinema Action","","DE"))
        assertEquals("IT",V2003EpgCountry.resolve("IT Sky Cinema Action","","DE"))
        assertEquals("IT",V2003EpgCountry.resolve("Sky Cinema Action","IT Movies","DE"))
        assertEquals("DE",V2003EpgCountry.next("AUTO"))
    }
}
''')
print("Country-qualified EPG requests and explicit per-playlist EPG country preference installed")
