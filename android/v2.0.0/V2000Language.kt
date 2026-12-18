package de.epimediahub.app.ui

import java.util.Locale

/** Country markers without delimiters are recognized only in station/category labels. */
internal object V2000Language {
    data class Hint(val code:String,val source:String)
    private val codes=mapOf("DE" to "DE","DEU" to "DE","GER" to "DE","IT" to "IT","ITA" to "IT",
        "EN" to "EN","ENG" to "EN","GB" to "EN","UK" to "EN","US" to "EN",
        "TR" to "TR","PL" to "PL","ES" to "ES","PT" to "PT","AL" to "AL","XK" to "XK","GR" to "GR")
    private val bare=Regex("""^\s*([A-Z]{2,3})(?=\s+\S)""")
    private fun stationCode(s:String):String? =
        V1104MovieIndex.language(s)?:bare.find(s)?.groupValues?.get(1)?.let{codes[it]}
    fun mediaLanguage(title:String,category:String):String? =
        V1104MovieIndex.language(title)?:stationCode(category)
    fun resolve(station:String,category:String,device:String):Hint {
        stationCode(station)?.let{return Hint(it,"Sender")}
        stationCode(category)?.let{return Hint(it,"Kategorie")}
        val d=device.substringBefore('-').substringBefore('_').uppercase(Locale.ROOT)
        return Hint(codes[d]?:d,"Gerät")
    }
    /** Foreign tags never pass; unknown tags remain a clearly marked fallback.
     * Confirmed identity and explicit language both matter; never prefer a merely
     * tentative tagged title over a confirmed title with unknown language. */
    fun offerPriority(tagged:String?,wanted:String,tentative:Boolean):Int =
        when {
            tagged!=null && tagged!=wanted -> -1
            tagged==wanted && !tentative -> 3
            tagged==null && !tentative -> 2
            tagged==wanted -> 1
            else -> 0
        }
}
