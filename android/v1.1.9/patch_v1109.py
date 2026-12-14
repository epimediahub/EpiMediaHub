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
            if(levels.any{it==0} || levels.distinct().size!=levels.size){
                // Without even an explicit language tag, identical names and quality
                // do not provide enough evidence to suggest a specific copy.
                if(sameLanguage.isEmpty())return Result(null,"ambiguous_variants")
                tentative=true
            }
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

# EFE TV and other provider labels: bracketed language markers, followed by
# optional quality and a separated release year. Keep sequel numbers intact.
p=java/"ui/V1104MovieIndex.kt";s=p.read_text()
a=s.index("        private val country=Regex(");b=s.index("\n",a)
s=s[:a]+r'''        private val country=Regex("""(?i)^\s*(?:\(\s*(DEU|DE|GER|ITA|IT|ENG|EN|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[-:|]?\s*\)|\[\s*(DEU|DE|GER|ITA|IT|ENG|EN|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[-:|]?\s*\]|\|?(DEU|DE|GER|ITA|IT|ENG|EN|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[:|\-–—])\s*""")'''+s[b:]
a=s.index("        private val yearEnd=Regex(");b=s.index("\n",a)
s=s[:a]+r'''        private val yearEnd=Regex("""(?:\s*\((19\d{2}|20\d{2})\)|\s*\[(19\d{2}|20\d{2})\]|(?<=\S)\s+(?:[-–—:|]\s*)?(19\d{2}|20\d{2}))\s*$""")'''+s[b:]
s=once(s,'        private fun language(raw:String):String?{','        internal fun language(raw:String):String?{')
s=once(s,'"GER"->"DE";"ITA"->"IT"','"GER","DEU"->"DE";"ITA"->"IT"')
p.write_text(s)
# Apply the very same language parser to the current station and category.
p=java/"ui/V1106DemandPolicy.kt";s=p.read_text()
s=once(s,'        explicit(station)?:explicit(category)?:device.uppercase(Locale.ROOT)',
    '        V1104MovieIndex.language(station)?:V1104MovieIndex.language(category)?:device.uppercase(Locale.ROOT)')
p.write_text(s)
# Re-key existing on-disk rows locally, preserving their last successful update.
# No provider request, deletion, or 24h wait is necessary after the app update.
p=java/"ui/V1108CatalogueCache.kt";s=p.read_text()
s=once(s,'''            execSQL("CREATE TABLE IF NOT EXISTS meta (p TEXT NOT NULL,k TEXT NOT NULL,profile TEXT NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(p,k))")
        }''','''            execSQL("CREATE TABLE IF NOT EXISTS meta (p TEXT NOT NULL,k TEXT NOT NULL,profile TEXT NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(p,k))")
            if(version<2){
                beginTransactionNonExclusive()
                try{
                    var last=0L
                    while(true){
                        val batch=rawQuery("SELECT rowid,n FROM catalog WHERE rowid>? ORDER BY rowid LIMIT 512",arrayOf(last.toString())).use{c->
                            buildList<Pair<Long,String>>{while(c.moveToNext())add(c.getLong(0) to c.getString(1))}
                        }
                        if(batch.isEmpty())break
                        compileStatement("UPDATE catalog SET t=? WHERE rowid=? AND t<>?").use{stmt->
                            for((id,name) in batch){
                                val key=V1104MovieIndex.key(name)
                                stmt.bindString(1,key);stmt.bindLong(2,id);stmt.bindString(3,key)
                                stmt.executeUpdateDelete()
                            }
                        }
                        last=batch.last().first
                    }
                    version=2
                    setTransactionSuccessful()
                }finally{endTransaction()}
            }
        }''')
p.write_text(s)
# Additional regression coverage for the exact provider spelling.
p=root/"app/src/test/java/de/epimediahub/app/ui/V1109DemandPolicyTest.kt"
s=p.read_text()
a=s.rindex("}")
s=s[:a]+'''    @Test fun efeCountryAndSeparatedYear()=runBlocking{
        val title="(DE-) Scary Movie 3 - 2003"
        assertEquals("scary movie 3",V1104MovieIndex.key(title))
        assertEquals("DE",V1104MovieIndex.language(title))
        assertEquals("DE",V1106DemandPolicy.language("(DE-) Sky Cinema","", "it"))
        val index=V1104MovieIndex.build(listOf(
            movie("a",title),movie("b","(IT-) Scary Movie 3 - 2003 UHD"),
            movie("c","[DE-] Scary Movie 4 - 2006"),movie("d","DE - Scary Movie 2 - 2001")))
        assertEquals("a",index.match(event("Scary Movie 3"),"DE").media?.id)
        assertEquals("a",index.match(event("Scary Movie 3 (2003)"),"DE").media?.id)
        assertEquals("b",index.match(event("Scary Movie 3"),"IT").media?.id)
        assertNull(index.match(event("Scary Movie 3 (2006)"),"DE").media)
        assertEquals("c",index.match(event("Scary Movie 4"),"DE").media?.id)
        assertEquals("d",index.match(event("Scary Movie 2"),"DE").media?.id)
    }
'''+s[a:]
p.write_text(s)
print("EFE TV parenthesized country labels, separated release years and local re-key migration applied")

# Normal mode uses one shared, skin-aware player card. The senior layouts
# and all playback callbacks / remote key behavior remain on their old paths.
p=java/"ui/PlayerScreen.kt";s=p.read_text()
s=once(s,"V1102OfferHost(vm,item,player,covered,v187SportOffer){","V1102OfferHost(vm,item,player,covered,v187SportOffer,accent){")
s=once(s,"if (v187SportOffer && !covered && route != null && vm.v1100Current(route)) V187SportModeOffer(",
    "if (v187SportOffer && !covered && route != null && vm.v1100Current(route)) V187SportModeOffer(\n        accent = accent,")
p.write_text(s)
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,"sportOffer:Boolean,onZap:(Int)->Unit){","sportOffer:Boolean,accent:Color,onZap:(Int)->Unit){")
s=once(s,"onDismiss:()->Unit,onZap:(Int)->Unit){","onDismiss:()->Unit,onZap:(Int)->Unit,accent:Color){\n    if(!V1100SimplePreferences.observe().enabled){\n        V1109PlayerOfferCard(\n            accent=accent, eyebrow=\"EPIMEDIAHUB · SMART ON DEMAND\", title=offer.programme.title,\n            detail=if(offer.source.contains(\"möglicher Titel-Treffer\"))\"Möglicher Treffer · Bitte den Videothektitel prüfen.\" else \"In \"+offer.source+\" verfügbar. Von Anfang an ansehen?\",\n            footnote=\"Videothek: \"+offer.media.name,\n            positive=\"Von Anfang an ansehen\", negative=\"Weiter Live-TV\",\n            tag=\"smart-ondemand\", acceptTag=\"smart-accept\", declineTag=\"smart-decline\",\n            onAccept=onAccept,onDismiss=onDismiss,onZap=onZap)\n        return\n    }")
s=once(s,"{d->offer=null;onZap(d)})","{d->offer=null;onZap(d)},accent)")
p.write_text(s)
p=java/"ui/V187SportModeOffer.kt";s=p.read_text()
s=once(s,"verified: Boolean = true, onZap: (Int) -> Unit\n) {",'''verified: Boolean = true, onZap: (Int) -> Unit, accent: Color = Color(0xFF397792)
) {
    if(!V1100SimplePreferences.observe().enabled){
        V1109PlayerOfferCard(
            accent=accent, eyebrow="EPIMEDIAHUB · SMART SPORT",
            title=if(verified)"50 fps verfügbar" else "Sportvariante gefunden",
            detail=if(verified)"Dieser Sender läuft mit 25 fps. Eine flüssigere 50-fps-Variante ist verfügbar."
                else "Eine passende Alternative ist vorhanden. Ihre Bildrate wird erst beim Wechsel geprüft.",
            footnote=if(verified)"25 fps → 50 fps · Flüssigere Bewegungen"
                else "Bei Fehlern, 25 fps oder Zeitüberschreitung kehrt die App zum ursprünglichen Sender zurück.",
            positive=if(verified)"50 fps nutzen" else "Variante testen",negative="Sender behalten",
            tag="sportmode-offer",acceptTag="sportmode-confirm",declineTag="sportmode-decline",
            onAccept=onYes,onDismiss=onNo,onZap=onZap)
        return
    }''')
p.write_text(s)
shutil.copy2(here/"V1109PlayerOfferCard.kt",java/"ui")
print("Normal mode: shared skin-aware sport and on-demand overlays; original senior layouts retained")

# Keep the existing remote-navigation regression test and exercise both
# presentations explicitly with the new skin accent.
p=root/"app/src/test/java/de/epimediahub/app/ui/V1100IntegrationTest.kt"
s=p.read_text()
s=once(s,'    @Test fun sportDialogForwardsChannelKeysWithoutChoosingAnAnswer() {','''    @Test fun sportDialogForwardsChannelKeysWithoutChoosingAnAnswer() =
        verifySportDialogChannelKeys(false)

    @Test fun seniorSportDialogForwardsChannelKeysWithoutChoosingAnAnswer() =
        verifySportDialogChannelKeys(true)

    private fun verifySportDialogChannelKeys(senior: Boolean) {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val store = V1100SimplePreferences
        val prefs = ctx.getSharedPreferences("epimedia_simple_mode", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()
        store.setEnabled(ctx, senior)
        try {''')
s=once(s,'                V187SportModeOffer({ answers++ }, { answers++ }, onZap = { direction = it })',
    '                V187SportModeOffer({ answers++ }, { answers++ }, onZap = { direction = it }, accent = androidx.compose.ui.graphics.Color(0xFF397792))')
s=once(s,'        compose.runOnIdle { assertEquals(1, direction); assertEquals(0, answers) }\n    }',
    '''        compose.runOnIdle { assertEquals(1, direction); assertEquals(0, answers) }
        } finally {
            prefs.edit().clear().commit()
        }
    }''')
p.write_text(s)
print("Sport popup signature compatible; remote navigation tested separately in normal and senior modes")
