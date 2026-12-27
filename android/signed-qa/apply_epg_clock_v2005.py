#!/usr/bin/env python3
"""Deterministic programme time parsing and provenance-safe display-only EPG."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/"app/src/main/java/de/epimediahub/app"
tests=Path(sys.argv[1])/"app/src/test/java/de/epimediahub/app"
def edit(p,old,new):
    p=Path(p); data=p.read_text(); count=data.count(old)
    if count!=1: raise RuntimeError(f"{p.name}: {count} matches for {old[:85]!r}")
    p.write_text(data.replace(old,new,1))
def section(p,start,end,new):
    p=Path(p);data=p.read_text()
    if data.count(start)!=1 or data.count(end)!=1: raise RuntimeError(f"{p.name}: section anchors")
    a=data.index(start);b=data.index(end,a+len(start));p.write_text(data[:a]+new+data[b:])
# A timestamp is an absolute instant. Never reinterpret an individual expired or
# future event by selecting whichever time zone happens to make it current.
p=root/"data/V166EpgRows.kt"
section(p,"    private fun date(text: String, zone: TimeZone): Long? {","    private inline fun <T>",'''    private fun date(text: String, zone: TimeZone): Long? {
        val raw = text.trim()
        val pattern = when {
            Regex("^[0-9]{14} [+-][0-9]{4}$").matches(raw) -> "yyyyMMddHHmmss Z"
            Regex("^[0-9]{14}[+-][0-9]{4}$").matches(raw) -> "yyyyMMddHHmmssZ"
            Regex("^[0-9]{14}$").matches(raw) -> "yyyyMMddHHmmss"
            Regex("^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$").matches(raw) -> "yyyy-MM-dd HH:mm:ss"
            else -> return null
        }
        val format = SimpleDateFormat(pattern, Locale.US).apply {
            isLenient = false
            timeZone = zone
        }
        return runCatching { format.parse(raw)?.time?.div(1000L) }.getOrNull()
    }

    @Suppress("UNUSED_PARAMETER")
    fun window(
        startTimestamp: String, stopTimestamp: String,
        startText: String, endText: String, now: Long,
        deviceZone: TimeZone = TimeZone.getDefault()
    ): Window? {
        fun validated(a: Long?, b: Long?): Window? =
            if (a != null && b != null && b > a && b - a <= 7L * 24 * 3600) Window(a, b) else null
        // The entire schedule uses the same interpretation. Explicit epochs
        // win, even for an expired programme. Calendar fallback uses only the
        // declared source/device timezone, never a guess based on NOW.
        return validated(epoch(startTimestamp).orElse { epoch(startText) },
            epoch(stopTimestamp).orElse { epoch(endText) })
            ?: validated(date(startText, deviceZone), date(endText, deviceZone))
    }

''')
edit(p,'''    internal fun parse(root: JSONObject, now: Long): List<EpgItem> {
        val rows = root.optJSONArray("epg_listings") ?: return emptyList()
        return parseRows(rows, now)
    }

    private fun parseRows(rows: JSONArray, now: Long): List<EpgItem> {
        val events = ArrayList<EpgItem>(minOf(rows.length(), 256))
        for (i in 0 until minOf(rows.length(), 256)) {''','''    internal fun parse(root: JSONObject, now: Long, limit: Int = 256): List<EpgItem> {
        val rows = root.optJSONArray("epg_listings")
            ?: root.optJSONObject("epg")?.optJSONArray("epg_listings") ?: return emptyList()
        val declared = root.optJSONObject("server_info")?.optString("timezone").orEmpty().trim()
        val zone = if (declared.isNotBlank() && declared in TimeZone.getAvailableIDs())
            TimeZone.getTimeZone(declared) else TimeZone.getDefault()
        return parseRows(rows, now, zone, limit.coerceIn(1,8192))
    }

    private fun parseRows(rows: JSONArray, now: Long, zone: TimeZone, limit:Int): List<EpgItem> {
        val events = ArrayList<EpgItem>(minOf(rows.length(), limit))
        for (i in 0 until minOf(rows.length(), limit)) {''')
edit(p,"                startText, endText, now) ?: continue","                startText, endText, now, zone) ?: continue")
# Conflicting intervals are not valid current events, even if a provider lists
# the previous row first. Identical duplicate rows are harmless.
p=root/"data/V163EpgQueue.kt"
edit(p,'''    fun current(events: List<EpgItem>, now: Long): EpgItem? =
        events.firstOrNull { it.start <= now && now < it.end && it.title.isNotBlank() }''','''    fun current(events: List<EpgItem>, now: Long): EpgItem? {
        var found: EpgItem? = null
        for (event in events) {
            if (event.start > now || now >= event.end || event.title.isBlank()) continue
            val previous = found
            if (previous != null && (previous.start != event.start || previous.end != event.end || previous.title != event.title)) return null
            if (previous == null) found = event
        }
        return found
    }''')
# One parser also covers the full EPG grid/archive (including millisecond epochs).
p=root/"data/EpgParityClient.kt"
section(p,"    private fun decoded(value: String): String {","    fun fullEpg(","")
section(p,"                val root = JSONObject(text(url))","            }.getOrDefault(emptyList())",'''                V166EpgRows.parse(JSONObject(text(url)), System.currentTimeMillis() / 1000L, limit=8192)
''')
section(p,"    private fun parseDate(value: String): Long {","\n}","")
edit(p,"import android.util.Base64\n","");edit(p,"import org.json.JSONArray\n","")
# Map the actual provider spelling (Premieren) to the exact German XMLTV identity.
p=root/"ui/V2004EpgIdentity.kt"
edit(p,'        add("DE","pl:SkyAction.pl","Sky Cinema Action","Sky Action")','        add("DE","pl:SkyAction.pl","Sky Cinema Action","Sky Action")\n        add("DE","de:SkyCinemaPremiere.de","Sky Cinema Premiere","Sky Cinema Premieren")')
edit(p,'''            if(result.verified(now()))return if(accepts(query,result.station))result else V1102Guide("conflict")''','''            if(result.verified(now()))return if(accepts(query,result.station))result else V1102Guide("conflict")
            if(result.status=="single-source") {
                // Display-only is opt-in and must identify a known exact station.
                val exactGeneric=query.country?.lowercase(Locale.ROOT)?.let{ c ->
                    query.name.endsWith(".$c",true) && result.station.equals("$c:${query.name}",true)
                }==true
                if(!(query.station!=null && accepts(query,result.station) || exactGeneric))return V1102Guide("conflict")
                return if(result.displayable(now()))result else V1102Guide("unavailable")
            }''')
# A separate display-only status cannot become a Smart On Demand recommendation.
p=root/"ui/V1102EpgClient.kt"
edit(p,'''    fun verified(now:Long)=status=="verified" && expires>now &&
        events.count{it.start<=now && now<it.end}==1''','''    fun verified(now:Long)=status=="verified" && expires>now &&
        events.count{it.start<=now && now<it.end}==1
    fun displayable(now:Long)=(status=="verified" || status=="single-source") && expires>now &&
        events.count{it.start<=now && now<it.end}==1''')
edit(p,'(hit.result.status!="verified" || hit.result.verified(now))','(hit.result.status !in setOf("verified","single-source") || hit.result.displayable(now))')
# Match both RC8 variants of the controls expression, fail closed for unexpected text.
s=p.read_text()
if 'guide?.status in setOf("verified","conflict")' in s:
    edit(p,'guide?.status in setOf("verified","conflict")','guide?.status in setOf("verified","conflict","single-source")')
elif 'guide?.status=="verified" || guide?.status=="conflict"' in s:
    edit(p,'guide?.status=="verified" || guide?.status=="conflict"','guide?.status=="verified" || guide?.status=="conflict" || guide?.status=="single-source"')
else:raise RuntimeError('unexpected controls anchor')
edit(p,'        if(guide.status=="conflict")return emptyList()','        if(guide.status=="conflict")return emptyList()\n        if(guide.status=="single-source")return if(guide.displayable(now))guide.events else emptyList()')
edit(p,'''        if(external?.verified(now)==true)external.events
        else if(external?.status=="conflict")emptyList() else playlist''','''        if(external?.displayable(now)==true)external.events
        else if(external?.status in setOf("conflict","single-source"))emptyList() else playlist''')
p=root/"MainViewModel.kt"
edit(p,'        if(external?.status=="verified"){','        if(external?.status=="single-source")return null // not independently confirmed for On Demand\n        if(external?.status=="verified"){')
edit(p,'if(cached?.verified(instant)==true &&','if(cached?.displayable(instant)==true &&')
edit(p,'now-last<45_000L && cached?.status!="verified"','now-last<45_000L && cached?.status !in setOf("verified","single-source")')
edit(p,'(old?.status!="verified" || old?.verified(time)==true)','(old?.status !in setOf("verified","single-source") || old?.displayable(time)==true)')
edit(p,'(result.verified(instant) || result.status=="conflict")','(result.displayable(instant) || result.status=="conflict")')
# The old test explicitly required the incorrect row-wise time guess. Replace
# it with tests protecting actual chronological intervals and overlapping rows.
p=tests/"data/V166EpgNowTest.kt"
section(p,'    @Test fun providerUtcCalendarCanRepairMismatchedEpochs() {','    @Test fun futureOnlyMustNotBeLabelledNow()', '''    @Test fun explicitEpochWinsOverConflictingCalendarEvenOutsideNow() {
        val now = seconds("2026-10-12 18:30:00", berlin)
        val utc = TimeZone.getTimeZone("UTC")
        val start = seconds("2026-10-12 16:00:00", utc)
        val shifted = V166EpgTimes.window("${start+7200}", "${start+10800}",
            "2026-10-12 16:00:00", "2026-10-12 17:00:00", now, berlin)
        assertNotNull(shifted)
        assertFalse(shifted!!.contains(now))
        assertEquals(start+7200, shifted.start)
    }

    @Test fun previousFilmNeverReappearsAfterItsRealEnd() {
        val now = seconds("2026-12-16 09:30:00",berlin)
        fun film(title:String,a:String,b:String):EpgItem {
            val start=seconds(a,berlin);val end=seconds(b,berlin)
            val w=V166EpgTimes.window("$start","$end",a,b,now,berlin)!!
            return EpgItem(title,"",w.start,w.end)
        }
        val old=film("In the Lost Lands","2026-12-16 07:15:00","2026-12-16 09:00:00")
        val current=film("Babygirl","2026-12-16 09:00:00","2026-12-16 10:55:00")
        assertEquals(current,V163Epg.current(listOf(old,current),now))
        assertNull(V163Epg.current(listOf(old),now))
        assertEquals(current,V163Epg.current(listOf(current,current.copy(description="other text")),now))
        assertNull(V163Epg.current(listOf(old.copy(end=now+180),current),now))
    }

    @Test fun explicitZoneInCalendarOnlyRowsIsHonoured() {
        val now=seconds("2026-12-16 09:30:00",berlin)
        val window=V166EpgTimes.window("","","20261216080000 +0000","20261216095500 +0000",now,berlin)
        assertNotNull(window)
        assertTrue(window!!.contains(now))
        assertEquals(seconds("2026-12-16 09:00:00",berlin),window.start)
    }

''')
p=tests/"ui/V2004EpgIdentityTest.kt"
# Retain the generic country fallback tests using a genuinely unmapped station.
s=p.read_text(); assert s.count('"DE Sky Cinema Premiere HD"')==2
s=s.replace('"DE Sky Cinema Premiere HD"','"DE Sky Cinema Family HD"').replace('"SkyCinemaPremiere.de","DE Sky Cinema Premiere"','"SkyCinemaFamily.de","DE Sky Cinema Family"').replace('listOf("SkyCinemaPremiere.de"),requested','listOf("SkyCinemaFamily.de"),requested')
assert s.endswith('}\n')
s=s[:-2]+'''    @Test fun premiereAliasesResolveToExactlyOneGermanStation() {
        for(name in listOf("DE Sky Cinema Premiere HD","DE Sky Cinema Premieren FHD","DE WOW Sky Cinema Premieren RAW")) {
            val q=V2004EpgIdentity.queries(name,"").single()
            assertEquals("de:SkyCinemaPremiere.de",q.name)
            assertFalse(V2004EpgIdentity.accepts(q,"de:SkyCinemaAction.de"))
            assertFalse(V2004EpgIdentity.accepts(q,"it:SkyCinemaPremiere.it"))
        }
        assertTrue(V2004EpgIdentity.queries("DE Sky Cinema Premiere +1","").isEmpty())
    }
    @Test fun singleSourceReplacesWrongDisplayWithoutDemandOrForeignMapping()=runBlocking {
        val events=listOf(EpgItem("Babygirl","",now-600,now+600))
        val wrong=listOf(EpgItem("In the Lost Lands","",now-900,now+100))
        val g=V1102Guide("single-source",events,now+60,station="de:SkyCinemaPremiere.de")
        val result=V2004EpgIdentity.resolve("DE Sky Cinema Premieren FHD","","AUTO","",{now}){g}
        assertEquals(g,result)
        assertEquals(events,V2004EpgDisplay.effective(g,wrong,now))
        assertFalse(g.verified(now))
        assertFalse(V1102EpgPolicy.safeForOffer(g,now))
        assertTrue(V2004EpgDisplay.effective(g,wrong,now+61).isEmpty())
        val mismatch=V2004EpgIdentity.resolve("DE Sky Cinema Premiere","","AUTO","",{now}){g.copy(station="it:SkyCinemaPremiere.it")}
        assertEquals("conflict",mismatch.status)
    }
}\n'''
p.write_text(s)
print('V2005: clock, unique current event, shared grid parser, explicit Premiere alias and display-only provenance installed')
