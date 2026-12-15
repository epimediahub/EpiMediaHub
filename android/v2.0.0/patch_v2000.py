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
