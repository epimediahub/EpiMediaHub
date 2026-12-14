#!/usr/bin/env python3
"""1.1.9 QA: language-first matching and local per-programme diagnosis."""
import os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]);java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.9 anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"ui/V1104MovieIndex.kt";s=p.read_text()
a=s.index("        val knownYear=matches.filter")
b=s.index("        val best=choices.sortedWith",a)
s=s[:a]+'''        val wanted=(language(event.title)?:preferredLanguage).uppercase(Locale.ROOT)
        fun candidateLanguage(m:MediaEntry)=language(m.name)?:language(m.categoryName)
        // Establish the requested language before evaluating variant identity.
        // Never allow an unrelated foreign-language remake to block a local match.
        val knownYear=matches.filter{targetYear!=null && yearOf(it)==targetYear}
        val unknownYear=matches.filter{yearOf(it)==null}
        val eligible=when{
            targetYear==null->matches
            knownYear.isNotEmpty()->knownYear
            unknownYear.isNotEmpty()->unknownYear
            else->emptyList()
        }
        if(eligible.isEmpty())return Result(null,"year_mismatch")
        val sameLanguage=eligible.filter{candidateLanguage(it)==wanted}
        val unknown=eligible.filter{candidateLanguage(it)==null}
        val choices=if(sameLanguage.isNotEmpty())sameLanguage else unknown
        if(choices.isEmpty())return Result(null,"language_mismatch")
        val years=choices.mapNotNull{yearOf(it)}.distinct()
        val ids=choices.mapNotNull{id(it)}.distinct()
        if(years.size>1 || ids.size>1)return Result(null,"ambiguous_identity")
        // Metadata-free copies with identical quality are suggestions, not a
        // confirmed identity. Display the actual selected title before playback.
        var tentative=false
        if(choices.size>1 && !(ids.size==1 && choices.all{id(it)==ids[0]}) &&
            !(years.size==1 && choices.all{yearOf(it)==years[0]})){
            val levels=choices.map{quality(it.name)}
            if(levels.any{it==0} || levels.distinct().size!=levels.size)tentative=true
        }
'''+s[b:]
s=once(s,'return Result(best,if(ids.isNotEmpty())"match_metadata" else if(years.isNotEmpty())"match_year" else "match_title")','return Result(best,if(tentative)"match_candidate" else if(ids.isNotEmpty())"match_metadata" else if(years.isNotEmpty())"match_year" else "match_title")')
p.write_text(s)
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''                        V1104DemandDiagnostics.record(key,match.reason)
                        val movie=match.media
                        if(movie!=null)return@withContext V1102Offer(event,movie.copy(sourceProfileId=profile.id),source="Ihrer Videothek",key=key)''','''                        V1104DemandDiagnostics.record(key,match.reason)
                        V1104DemandDiagnostics.detail(live.name,event.title,
                            "Cache-Treffer: "+movies.size+" · Sprache: "+language+" · "+match.reason+
                            (match.media?.let{" · VOD: "+it.name}?:""))
                        val movie=match.media
                        if(movie!=null)return@withContext V1102Offer(event,movie.copy(sourceProfileId=profile.id),
                            source=if(match.reason=="match_candidate")"Ihrer Videothek · möglicher Titel-Treffer" else "Ihrer Videothek",key=key)''')
s=once(s,'''                                V1104DemandDiagnostics.record(key,"index_loading")
                                return@withContext null
                            }
                            val client=XtreamClient(profile)''','''                                V1104DemandDiagnostics.record(key,"index_loading")
                                V1104DemandDiagnostics.detail(live.name,event.title,"Kein fertiger Film-Cache für diese Playlist")
                                return@withContext null
                            }
                            val client=XtreamClient(profile)''')
s=once(s,'''            V1104DemandDiagnostics.record(item.resumeKey,"route_pending")
            return null''','''            V1104DemandDiagnostics.record(item.resumeKey,"route_pending")
            V1104DemandDiagnostics.detail(item.name,"","Wiedergabe noch nicht bestätigt")
            return null''')
s=once(s,'''        if(external?.status=="conflict"){V1104DemandDiagnostics.record(key,"guide_conflict");return null}''','''        if(external?.status=="conflict"){
            V1104DemandDiagnostics.record(key,"guide_conflict")
            V1104DemandDiagnostics.detail(item.name,"","Externe EPG-Quellen widersprechen sich; Abgleich gesperrt")
            return null
        }''')
s=once(s,'''            V1104DemandDiagnostics.record(key,"not_trusted");return null''','''            V1104DemandDiagnostics.record(key,"not_trusted")
            V1104DemandDiagnostics.detail(item.name,"","Playlist-EPG nicht freigegeben")
            return null''')
s=once(s,'''        return safe(fallback).also{if(it==null)V1104DemandDiagnostics.record(key,if(event!=null)"boundary" else "guide_missing")}''','''        return safe(fallback).also{if(it==null){
            V1104DemandDiagnostics.record(key,if(event!=null)"boundary" else "guide_missing")
            V1104DemandDiagnostics.detail(item.name,event?.title.orEmpty(),
                if(event!=null)"Sendungsgrenze" else "Kein eindeutiger aktueller EPG-Eintrag")
        }}''')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'    private var revision by mutableIntStateOf(0)','''    private var revision by mutableIntStateOf(0)
    private var detailText=""
    @Synchronized fun detail(station:String,title:String,result:String){
        val next="Sender: "+station.take(120)+"\\nEPG: "+title.take(180)+"\\n"+result.take(400)
        if(next!=detailText){detailText=next;revision++}
    }''')
s=once(s,'else "Zuletzt: "+label(lastReason)+" · "+counts.entries.joinToString(" | "){label(it.key)+": "+it.value}', '''else (if(detailText.isBlank())"" else detailText+"\\n")+"Zuletzt: "+label(lastReason)+" · "+counts.entries.joinToString(" | "){label(it.key)+": "+it.value}''')
s=once(s,'"language_mismatch"->"Sprache abweichend";','"language_mismatch"->"Sprache abweichend";"match_candidate"->"Möglicher Titel-Treffer";')
p.write_text(s)
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,'                Text("In "+offer.source+" verfügbar. Möchten Sie von Anfang an schauen?",color=Color.White,fontSize=17.sp)', '''                Text("Videothek: "+offer.media.name,color=pale,fontSize=15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                Text(if(offer.source.contains("möglicher Titel-Treffer"))"Möglicher Titel-Treffer. Bitte den Videothektitel prüfen."
                    else "In "+offer.source+" verfügbar. Möchten Sie von Anfang an schauen?",color=Color.White,fontSize=17.sp)''')
p.write_text(s)
shutil.copy2(here/"V1109DemandPolicyTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1108","versionCode = 1109")
s=once(s,'versionName = "1.1.8"','versionName = "1.1.9"')
p.write_text(s)
print("Language-first matching and local programme diagnostics installed")
