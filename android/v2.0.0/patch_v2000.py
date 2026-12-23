#!/usr/bin/env python3
"""2.0 candidate: conservative language resolution, offer ranking, diagnostic visibility."""
import os, shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"])
java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"2.0 anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)

p=java/"ui/V1106DemandPolicy.kt";s=p.read_text()
a=s.index("    fun language(station:")
b=s.index("\n",s.index("V1104MovieIndex.language(station)",a))
s=s[:a]+'''    fun language(station:String,category:String,device:String):String =
        V2000Language.resolve(station,category,device).code'''+s[b:]
p.write_text(s)

p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''                    val language=V1106DemandPolicy.language(live.name,category,java.util.Locale.getDefault().language)
                    val sources=V1110CatalogueScope.ordered(state.playlists,profile)''','''                    val hint=V2000Language.resolve(live.name,category,java.util.Locale.getDefault().language)
                    val language=hint.code
                    val sources=V1110CatalogueScope.ordered(state.playlists,profile)''')
s=once(s,'''                    val diagnostics=mutableListOf<String>()
                    var pending=false
                    var tentative:V1102Offer?=null''','''                    val diagnostics=mutableListOf("Sprache: "+language+" ("+hint.source+")")
                    var pending=false
                    var tentative:V1102Offer?=null
                    var tentativePriority=-1''')
s=once(s,'''                            diagnostics.add(source.name+": Verbindung")
                            continue''','''                            diagnostics.add(source.name+": route_pending")
                            V1104DemandDiagnostics.record(key,"route_pending")
                            continue''')
s=once(s,'''                                val match=V1104MovieIndex.build(movies).match(event,language)
                                diagnostics.add(source.name+": "+movies.size+" · "+match.reason)''','''                                val index=V1104MovieIndex.build(movies)
                                val match=index.match(event,language)
                                diagnostics.add(source.name+": SQL="+movies.size+" Index="+index.size+" · "+match.reason)''')
s=once(s,'''                                if(movie!=null && movie.streamUrl.isNotBlank() && v1110RouteReady(source)){
                                    val offer=V1102Offer(event,movie.copy(sourceProfileId=source.id),
                                        source="Videothek: "+source.name+
                                            (if(match.reason=="match_candidate")" · möglicher Titel-Treffer" else ""),key=key)
                                    if(match.reason=="match_candidate"){
                                        if(tentative==null)tentative=offer
                                    }else{
                                        V1104DemandDiagnostics.detail(live.name,event.title,
                                            "Treffer · "+source.name+" · VOD: "+movie.name)
                                        return@withContext offer
                                    }
                                }''','''                                if(movie!=null){
                                    if(movie.streamUrl.isBlank()){
                                        diagnostics.add(source.name+": stream_url_blank")
                                        V1104DemandDiagnostics.record(key,"stream_url_blank")
                                        continue
                                    }
                                    if(!v1110RouteReady(source)){
                                        diagnostics.add(source.name+": route_pending_after_match")
                                        V1104DemandDiagnostics.record(key,"route_pending")
                                        continue
                                    }
                                    val tagged=V1104MovieIndex.language(movie.name)?:V1104MovieIndex.language(movie.categoryName)
                                    val priority=V2000Language.offerPriority(tagged,language,match.reason=="match_candidate")
                                    if(priority<0)continue
                                    val uncertain=match.reason=="match_candidate"
                                    val offer=V1102Offer(event,movie.copy(sourceProfileId=source.id),
                                        source="Videothek: "+source.name+
                                            (if(uncertain)" · möglicher Titel-Treffer" else "")+
                                            (if(tagged==null)" · Sprache nicht bestätigt" else ""),key=key)
                                    if(priority==3){
                                        V1104DemandDiagnostics.detail(live.name,event.title,
                                            (diagnostics+"Treffer · "+source.name).joinToString(" | "))
                                        return@withContext offer
                                    }
                                    if(priority>tentativePriority){tentative=offer;tentativePriority=priority}
                                }''')
p.write_text(s)
shutil.copy2(here/"V2000Language.kt",java/"ui")
shutil.copy2(here/"V2000LanguageTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1110","versionCode = 2000")
s=once(s,'versionName = "1.1.10"','versionName = "2.0.0"')
p.write_text(s)
print("2.0 candidate: language hints, conservative multi-source preference and match diagnostics")


# Canonical title policy: unmarked four-digit suffixes may be part of a title.
# Only remove a bare year when independent metadata confirms it.
p=java/"ui/V1104MovieIndex.kt";s=p.read_text()
a=s.index("        private val yearEnd=Regex(");b=s.index("\n",a)
s=s[:a]+r'''        private val yearEnd=Regex("""(?:\s*\((19\d{2}|20\d{2})\)|\s*\[(19\d{2}|20\d{2})\]|(?<=\S)\s*[-–—:|]\s*(19\d{2}|20\d{2}))\s*$""")'''+s[b:]
s=once(s,'''        private fun yearOfName(raw:String):String?{''',r'''        internal fun keyWithYear(raw:String,knownYear:String?):String{
            var title=raw.trim()
            repeat(5){title=format.replace(title,"").trim()}
            if(knownYear!=null && knownYear.matches(Regex("""(?:19|20)\d{2}"""))){
                title=Regex("""(?<=\S)\s+"""+knownYear+"""$""").replace(title,"").trim()
            }
            return key(title)
        }
        internal fun eventYear(event:EpgItem):String? =
            yearOfName(event.title)?:yearText.find(event.description)?.groupValues?.get(1)
        private fun yearOfName(raw:String):String?{''')
s=once(s,'                val k=key(m.name)','                val k=keyWithYear(m.name,yearOf(m))')
s=once(s,'        val k=V1108DemandPolicy.eventKey(event.title)','        val k=V1108DemandPolicy.eventKey(event)')
s=once(s,'        val targetYear=yearOfName(event.title)?:yearText.find(event.description)?.groupValues?.get(1)','        val targetYear=eventYear(event)')
a=s.index("        val wanted=(language(event.title)?:preferredLanguage)")
b=s.index("        val years=choices.",a)
s=s[:a]+'''        val wanted=(V1108DemandPolicy.eventLanguage(event.title)?:preferredLanguage).uppercase(Locale.ROOT)
        fun candidateLanguage(m:MediaEntry)=V2000Language.mediaLanguage(m.name,m.categoryName)
        // Foreign candidates must not eliminate a same-language candidate with
        // missing year metadata. Reject known conflicting years in every bucket.
        val compatible=matches.filter{candidateLanguage(it)==wanted || candidateLanguage(it)==null}
        if(compatible.isEmpty())return Result(null,"language_mismatch")
        fun byYear(group:List<MediaEntry>):List<MediaEntry>{
            if(targetYear==null)return group
            val exact=group.filter{yearOf(it)==targetYear}
            return exact.ifEmpty{group.filter{yearOf(it)==null}}
        }
        val sameLanguage=byYear(compatible.filter{candidateLanguage(it)==wanted})
        val unknown=byYear(compatible.filter{candidateLanguage(it)==null})
        val choices=sameLanguage.ifEmpty{unknown}
        if(choices.isEmpty())return Result(null,"year_mismatch")
'''+s[b:]
s=once(s,'        var tentative=false','        var tentative=targetYear!=null && choices.none{yearOf(it)==targetYear}')
p.write_text(s)

p=java/"ui/V1108DemandPolicy.kt";s=p.read_text()
s=once(s,'package de.epimediahub.app.ui','package de.epimediahub.app.ui\n\nimport de.epimediahub.app.model.EpgItem')
s=once(s,'    fun eventKey(title:String):String=V1104MovieIndex.key(broadcastPrefix.replace(title,""))',
'''    private fun titleOnly(title:String):String=broadcastPrefix.replace(title,"")
    fun eventKey(title:String):String=V1104MovieIndex.key(titleOnly(title))
    fun eventKey(event:EpgItem):String=V1104MovieIndex.keyWithYear(titleOnly(event.title),V1104MovieIndex.eventYear(event))
    fun eventLanguage(title:String):String?=V1104MovieIndex.language(titleOnly(title))''')
p.write_text(s)

# Re-key existing SQLite data atomically, retaining old timestamps and rows.
p=java/"ui/V1108CatalogueCache.kt";s=p.read_text()
s=once(s,'            if(version<2){','            if(version<3){')
s=once(s,'SELECT rowid,n FROM catalog WHERE rowid>? ORDER BY rowid LIMIT 512',
         'SELECT rowid,n,y FROM catalog WHERE rowid>? ORDER BY rowid LIMIT 512')
s=once(s,'buildList<Pair<Long,String>>{while(c.moveToNext())add(c.getLong(0) to c.getString(1))}',
         'buildList<Triple<Long,String,String>>{while(c.moveToNext())add(Triple(c.getLong(0),c.getString(1),c.getString(2)))}')
s=once(s,'for((id,name) in batch){','for((id,name,year) in batch){')
s=once(s,'val key=V1104MovieIndex.key(name)','val key=V1104MovieIndex.keyWithYear(name,year)')
s=once(s,'last=batch.last().first','last=batch.last().first') if False else s
s=once(s,'                    version=2','                    version=3')
s=once(s,'val title=V1104MovieIndex.key(item.name)','val title=V1104MovieIndex.keyWithYear(item.name,item.year)')
p.write_text(s)

p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'                    val language=hint.code','                    val language=V1108DemandPolicy.eventLanguage(event.title)?:hint.code')
s=once(s,'V1108DemandPolicy.eventKey(event.title)','V1108DemandPolicy.eventKey(event)')
s=once(s,'V1104MovieIndex.language(movie.name)?:V1104MovieIndex.language(movie.categoryName)','V2000Language.mediaLanguage(movie.name,movie.categoryName)')
s=s.replace('(V1104MovieIndex.language(it.name)?:V1104MovieIndex.language(it.categoryName))','V2000Language.mediaLanguage(it.name,it.categoryName)')
s=once(s,'''                        val cached=if(last==0L && !refreshAll)
                            xtreamLibraryCache[catalogueKey(profile,kind)]?.takeIf{it.isNotEmpty()} else null
                        val entries=cached?:client.entries(kind,checkActive={importContext.ensureActive()})''',
'''                        // UI caches may be filtered or incomplete. Only a full
                        // provider metadata response can create a daily snapshot.
                        val entries=client.entries(kind,checkActive={importContext.ensureActive()})''')
s=once(s,'                    val saved=if(last>0L)" · bisher "+count else ""',
'''                    val ageHours=if(last>0L)((System.currentTimeMillis()-last).coerceAtLeast(0L)/3_600_000L) else 0L
                    val saved=if(last>0L)" · bisher "+count+" · "+ageHours+" h" else ""''')
s=once(s,'V1110CacheStatus.set(profile,kind,"Bereit · "+count)','V1110CacheStatus.set(profile,kind,"Bereit · "+count+" · "+ageHours+" h")')
s=once(s,'                         catch(_:Exception){diagnostics.add(source.name+": Abruffehler")}',
'''                         catch(_:Exception){
                            diagnostics.add(source.name+": Abruffehler")
                            V1104DemandDiagnostics.record(key,"error")
                         }''')
p.write_text(s)

p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'+result.take(400)','+result.take(1200)')
s=once(s,'        "language_mismatch"->"Sprache abweichend";',
'''        "stream_url_blank"->"Stream-Adresse fehlt";"route_pending"->"Verbindung nicht bereit";
        "language_mismatch"->"Sprache abweichend";''') if '"route_pending"->' not in s else once(s,'        "language_mismatch"->"Sprache abweichend";','        "stream_url_blank"->"Stream-Adresse fehlt";"language_mismatch"->"Sprache abweichend";')
p.write_text(s)
print("2.0: unified title/year keys, v3 transactional cache migration, complete metadata imports and per-source diagnostics")
