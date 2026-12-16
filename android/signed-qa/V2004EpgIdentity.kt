package de.epimediahub.app.ui

import java.util.Locale

/** EPG identity, never playback identity. Provider stream IDs are not authoritative. */
internal object V2004EpgIdentity {
    data class Query(val name:String,val country:String?,val station:String?=null)
    private val countries=mapOf(
        "DE" to "DE","DEU" to "DE","GER" to "DE","GERMANY" to "DE","DEUTSCHLAND" to "DE","GERMAN" to "DE","DACH" to "DE",
        "IT" to "IT","ITA" to "IT","ITALIA" to "IT","ITALY" to "IT","ITALIAN" to "IT",
        "TR" to "TR","TUR" to "TR","TURKEY" to "TR","TÜRKIYE" to "TR","PL" to "PL","POL" to "PL","POLAND" to "PL","POLSKA" to "PL",
        "ES" to "ES","ESP" to "ES","SPAIN" to "ES","ESPAÑA" to "ES","PT" to "PT","PRT" to "PT","PORTUGAL" to "PT",
        "AL" to "AL","ALB" to "AL","ALBANIA" to "AL","XK" to "XK","KOSOVO" to "XK",
        "GR" to "GR","GRC" to "GR","GREECE" to "GR","EN" to "EN","UK" to "EN","GB" to "EN","US" to "EN")
    private val marker=Regex("""(?i)^\s*[|\[({]*\s*([\p{L}]+)(?=\s|[|\])}:_\-])\s*[|\])}:_\-]*\s*""")
    private val quality=Regex("""(?i)^\s*(?:\[|\(|\|)?(?:VIP|RAW|4K|8K|UHD|FHD|HD|SD|HEVC|H\.?26[45]|BACKUP)(?=\s|[|\]):_\-])(?:\]|\)|\|)?[\s:|_\-]*""")
    private val wow=Regex("""(?i)^WOW[\s:|_\-]+(?=Sky\s)""")
    private val shift=Regex("""(?i)(?:\+\s*\d+(?:\s*h)?|\bPLUS\s+\d+|\b\d+\s*(?:hour|std|stunde|h))\s*$""")
    private val compact=Regex("""[^\p{L}\p{N}]+""")
    private fun norm(s:String)=compact.replace(s.lowercase(Locale.ROOT),"")
    private fun markerCode(s:String)=marker.find(s)?.let{countries[it.groupValues[1].uppercase(Locale.ROOT)]}
    private fun stripMarker(s:String)=marker.find(s)?.takeIf{markerCode(s)!=null}?.let{s.substring(it.range.last+1)}?:s
    data class Name(val label:String,val country:String?)
    fun clean(s:String):Name {
        var label=V1100StationGrouping.displayName(s)
        var code:String?=null
        repeat(5) {
            val previous=label
            val detected=markerCode(label)
            if(detected!=null) {
                if(code!=null && code!=detected)return Name("",null)
                code=detected
                label=stripMarker(label)
            }
            label=V1100StationGrouping.displayName(quality.replace(label,"")).trim()
            if(label==previous)return@repeat
        }
        if(code=="DE")label=wow.replace(label,"")
        return Name(label.trim().take(120),code)
    }
    fun country(station:String,category:String,configured:String):String? =
        clean(station).country?:clean(category).country?:countries[category.trim().uppercase(Locale.ROOT)]?:V2000Language.stationLanguage(station)
        ?:V2000Language.categoryLanguage(category)?:configured.takeIf{it!="AUTO" && it in countries.values}
    private data class Alias(val country:String,val id:String)
    // Exact aliases already known by EpiSmart EPG. No substring matching.
    // Sky Action is the explicitly audited German mapping on the production server.
    private val aliases=buildMap<String,List<Alias>> {
        fun add(c:String,id:String,vararg names:String) {
            for(n in names) {val k=norm(n);put(k,get(k).orEmpty()+Alias(c,id))}
        }
        add("DE","de:RTL.de","RTL","RTL Deutschland")
        add("DE","de:RTLZWEI.de","RTLZWEI","RTL Zwei","RTL 2","RTL II")
        add("DE","de:ProSiebenMAXX.de","ProSieben MAXX","Pro7 Maxx","Pro 7 Maxx")
        add("DE","de:ProSieben.de","ProSieben","Pro7","Pro 7")
        add("DE","de:DasErste.de","Das Erste","ARD","Das Erste ARD")
        add("DE","de:ZDF.de","ZDF")
        add("DE","de:SAT1.de","Sat 1","Sat.1")
        add("DE","de:VOX.de","VOX")
        add("DE","de:KabelEins.de","Kabel Eins","Kabel 1")
        add("DE","pl:SkyAction.pl","Sky Cinema Action","Sky Action")
        add("IT","it:Rai1.it","Rai 1","Rai Uno")
    }
    private val ambiguous=Regex("""(?i)^(Sky|DAZN|HBO|Discovery|National Geographic|TLC|Eurosport|Nickelodeon|Disney|RTL|MTV|History)(?:\b|\s|$)""")
    fun queries(name:String,category:String,configured:String="AUTO"):List<Query> {
        val n=clean(name)
        val c=country(name,category,configured)
        val label=if(c=="DE")wow.replace(n.label,"") else n.label
        if(label.length<2 || shift.containsMatchIn(label))return emptyList()
        val known=aliases[norm(label)].orEmpty().filter{c==null || it.country==c}.distinct().singleOrNull()
        if(known!=null && (c!=null || !ambiguous.containsMatchIn(label) || norm(label)=="rtl")){
            val q=if(known.id=="pl:SkyAction.pl")"DE Sky Cinema Action" else known.id
            return listOf(Query(q,known.country,known.id))
        }
        if(c==null)return if(ambiguous.containsMatchIn(label))emptyList() else listOf(Query(label,null))
        // Exact XMLTV-style ID, then a country-qualified display alias.
        // Never fall back to a differently scoped bare name or the provider's EPG ID.
        val id=compact.replace(label,"")
        if(id.length<2)return emptyList()
        val suffix=c.lowercase(Locale.ROOT)
        return listOf(Query("$id.$suffix",c),Query("$c $label",c)).distinct()
    }
    fun accepts(query:Query,station:String):Boolean {
        if(station.isBlank())return false
        if(query.station!=null)return station.equals(query.station,true)
        val c=query.country?:return true // exact, globally unique alias in the server map
        val prefix=station.substringBefore(':',"")
        return prefix.equals(c,true)
    }
    suspend fun resolve(name:String,category:String,configured:String,id:String,now:()->Long,
        fetch:suspend (Query)->V1102Guide):V1102Guide {
        val wrongId=contradicts(name,category,configured,id)
        var last=V1102Guide("unmapped")
        for(query in queries(name,category,configured)) {
            val result=fetch(query)
            if(result.verified(now()))return if(accepts(query,result.station))result else V1102Guide("conflict")
            if(result.status=="conflict")return result
            if(result.status=="unverified")return if(wrongId)V1102Guide("conflict") else result
            last=if(result.status=="verified")V1102Guide("unavailable") else result
            if(last.status=="unavailable")break
        }
        return if(wrongId)V1102Guide("conflict") else last
    }
    /** A known foreign/different canonical EPG ID is hard evidence against a fallback. */
    fun contradicts(name:String,category:String,configured:String,id:String):Boolean {
        val q=queries(name,category,configured).firstOrNull()?:return false
        val expected=q.station?:return false
        if(id.isBlank())return false
        val idKey=id.substringAfter(':').lowercase(Locale.ROOT)
        val actual=aliases.values.flatten().distinct().singleOrNull{
            it.id.substringAfter(':').equals(idKey,true) || it.id.equals(id,true)
        }?:return false
        return !actual.id.equals(expected,true)
    }
}
