#!/usr/bin/env python3
"""Exact EFE-TV label compatibility; never merge playback stations or guess titles."""
from pathlib import Path
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
tests=project/"app/src/test/java/de/epimediahub/app/ui"
def edit(path,old,new):
    p=root/path
    s=p.read_text()
    if s.count(old)!=1: raise SystemExit(f"Unexpected anchor {path}: {old[:90]!r}")
    p.write_text(s.replace(old,new,1))

# EPG only: use a precise station-name lookup for the German Sky/WOW label,
# never use a possibly borrowed vendor EPG identifier to override it.
# The server still has to verify that exact station; unmapped keeps direct
# playlist display/trust policy. Preserve +1, Premiere, Action, etc.
edit("ui/V1102EpgClient.kt",
     "            val key=item.epgId.take(160) to V1100StationGrouping.displayName(item.name).take(160)",
     "            val key=V2002EfeIdentity.epgKey(item.epgId,item.name)")

edit("ui/V2000Language.kt",'''    fun mediaLanguage(title:String,category:String):String? =
        V1104MovieIndex.language(title)?:stationCode(category)''','''    internal fun categoryLanguage(category:String):String? = stationCode(category)
    fun mediaLanguage(title:String,category:String):String? {
        V1104MovieIndex.language(title)?.let{return it}
        val categoryCode=categoryLanguage(category)
        if(V2002EfeIdentity.germanBareTitle(title,categoryCode)!=null)return "DE"
        return categoryCode
    }''')
edit("ui/V1104MovieIndex.kt",'''                map.getOrPut(k){ArrayList(1)}.add(m);n++''','''                map.getOrPut(k){ArrayList(1)}.add(m);n++
                val alternate=V2002EfeIdentity.germanBareTitle(
                    m.name,V2000Language.categoryLanguage(m.categoryName))
                    ?.let{keyWithYear(it,yearOf(m))}
                if(alternate!=null && alternate.length>=2 && alternate!=k)
                    map.getOrPut(alternate){ArrayList(1)}.add(m)''')
# If an exact unmodified identity exists, don't let the speculative alternate
# create false ambiguity or displace it. Preserve all original media metadata.
edit("ui/V1104MovieIndex.kt",'''        val choices=sameLanguage.ifEmpty{unknown}
        if(choices.isEmpty())return Result(null,"year_mismatch")''','''        val original=compatible.filter{keyWithYear(it.name,yearOf(it))==k}
        val exact=byYear(original.filter{candidateLanguage(it)==wanted})
            .ifEmpty{byYear(original.filter{candidateLanguage(it)==null})}
        val choices=exact.ifEmpty{sameLanguage.ifEmpty{unknown}}
        if(choices.isEmpty())return Result(null,"year_mismatch")''')
edit("ui/V1104MovieIndex.kt",'                if(sameLanguage.isEmpty())return Result(null,"ambiguous_variants")',
    '                if(choices.none{candidateLanguage(it)==wanted})return Result(null,"ambiguous_variants")')
edit("ui/V1104MovieIndex.kt",'''        var tentative=targetYear!=null && choices.none{yearOf(it)==targetYear}''','''        var tentative=(targetYear!=null && choices.none{yearOf(it)==targetYear}) ||
            choices.all{keyWithYear(it.name,yearOf(it))!=k}''')
# Query the original daily index using explicit alternate keys; no database
# rebuild or migration is needed. No SQL wildcard/fuzzy scan.
edit("ui/V1108CatalogueCache.kt",'''    fun find(p:PlaylistProfile,kind:MediaKind,title:String):List<MediaEntry>?{
        if(updated(p,kind)==0L)return null
        return db.rawQuery("SELECT id,n,y,tm,cat,cn,ext,adult,age FROM catalog WHERE p=? AND k=? AND t=?",
            arrayOf(identity(p),kind.name,title)).use{c->''','''    fun find(p:PlaylistProfile,kind:MediaKind,title:String,language:String?=null):List<MediaEntry>?{
        if(updated(p,kind)==0L)return null
        val keys=if(kind==MediaKind.MOVIE) V2002EfeIdentity.sqlKeys(title,language)
            else listOf(title)
        val slots=keys.joinToString(","){"?"}
        return db.rawQuery("SELECT id,n,y,tm,cat,cn,ext,adult,age FROM catalog WHERE p=? AND k=? AND t IN ("+slots+")",
            (listOf(identity(p),kind.name)+keys).toTypedArray()).use{c->''')
edit("MainViewModel.kt",'''                                    val rows=v1108Cache.find(source,MediaKind.MOVIE,V1108DemandPolicy.eventKey(event))''','''                                    val rows=v1108Cache.find(source,MediaKind.MOVIE,
                                        V1108DemandPolicy.eventKey(event),language)''')
edit("MainViewModel.kt",'''                    val diagnostics=mutableListOf("Sprache: "+language+" ("+hint.source+")")''','''                    val diagnostics=mutableListOf("Sprache: "+language+" ("+hint.source+")",
                        "EPG: "+(if(guide.status=="verified")"extern verifiziert" else "Playlist"))''')
dest=root/"ui/V2002EfeIdentity.kt"
assert not dest.exists()
dest.write_text(r"""package de.epimediahub.app.ui

/** Conservative exact aliases; no substring, franchise or generic WOW matching. */
internal object V2002EfeIdentity {
    private val wowSky=Regex(""" + '"""' + r"""(?i)^\s*(?:DEU|DE|GER)(?:\s+|\s*[-:|]\s*)WOW\s+(Sky\s+\S.*)$""" + '"""' + r""")
    private val bareGerman=Regex(""" + '"""' + r"""^\s*(?:DEU|DE|GER)\s+(\S.*)$""" + '"""' + r""")
    fun epgKey(id:String,name:String):Pair<String,String> {
        val display=V1100StationGrouping.displayName(name)
        val sky=wowSky.matchEntire(display)?.groupValues?.get(1)
        return if(sky!=null) "" to sky.take(160)
            else id.take(160) to display.take(160)
    }
    fun germanBareTitle(name:String,categoryLanguage:String?):String? {
        if(categoryLanguage!=null && categoryLanguage!="DE")return null
        return bareGerman.matchEntire(name)?.groupValues?.get(1)
    }
    fun sqlKeys(title:String,language:String?):List<String> =
        if(language=="DE" && title.isNotBlank())
            listOf(title,"de "+title,"deu "+title,"ger "+title).distinct()
        else listOf(title)
}
""")
test=tests/"V2002EfeIdentityTest.kt"
assert not test.exists()
test.write_text('''package de.epimediahub.app.ui

import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class V2002EfeIdentityTest {
    @Test fun exactQualifiedSkyChannelUsesNameNotBorrowedId() {
        assertEquals("" to "Sky Cinema Premiere",V2002EfeIdentity.epgKey(
            "unrelated.id","DE WOW Sky Cinema Premiere FHD"))
        assertEquals("" to "Sky Cinema Action +1",V2002EfeIdentity.epgKey(
            "bad.id","DE WOW Sky Cinema Action +1"))
        assertEquals("id" to "IT WOW Sky Cinema",V2002EfeIdentity.epgKey(
            "id","IT WOW Sky Cinema HD"))
        assertEquals("id" to "DE WOW Music",V2002EfeIdentity.epgKey(
            "id","DE WOW Music HD"))
    }
    @Test fun bareGermanTagUsesExactIndexKeysAndRetainsOtherLanguages() {
        assertEquals(listOf("scary movie 3","de scary movie 3","deu scary movie 3","ger scary movie 3"),
            V2002EfeIdentity.sqlKeys("scary movie 3","DE"))
        assertEquals(listOf("scary movie 3"),V2002EfeIdentity.sqlKeys("scary movie 3","IT"))
        assertNull(V2002EfeIdentity.germanBareTitle("De prachtige film",null))
        assertNull(V2002EfeIdentity.germanBareTitle("DE Title","IT"))
    }
    @Test fun bareGermanTitleMatchesAsSuggestionAndPreservesOriginalName()=runBlocking {
        val row=MediaEntry("de","DE Scary Movie 3 - 2003",MediaKind.MOVIE,
            streamUrl="https://example.invalid/de")
        val foreign=MediaEntry("it","(IT-) Scary Movie 3 - 2003",MediaKind.MOVIE,
            streamUrl="https://example.invalid/it")
        val index=V1104MovieIndex.build(listOf(row,foreign))
        val match=index.match(EpgItem("Scary Movie 3 (2003)","",1,1000),"DE")
        assertEquals(row,match.media)
        assertEquals("match_candidate",match.reason)
        assertNull(index.match(EpgItem("Scary Movie 4","",1,1000),"DE").media)
        assertNull(index.match(EpgItem("Scary Movie 3 (2006)","",1,1000),"DE").media)
    }
    @Test fun exactOriginalIdentityOutranksSpeculativeAlias()=runBlocking {
        val rows=listOf(
            MediaEntry("exact","(DE-) Alien (1979)",MediaKind.MOVIE,streamUrl="https://example.invalid/a"),
            MediaEntry("bare","DE Alien (2000)",MediaKind.MOVIE,streamUrl="https://example.invalid/b"))
        assertEquals("exact",V1104MovieIndex.build(rows).match(
            EpgItem("Alien","",1,1000),"DE").media?.id)
    }
}
''')
print("Exact German EFE identity aliases and EPG provenance prepared.")
