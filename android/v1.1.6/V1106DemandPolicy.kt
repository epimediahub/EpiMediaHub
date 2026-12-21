package de.epimediahub.app.ui

import java.util.Locale
import de.epimediahub.app.model.EpgItem

internal object V1106DemandPolicy {
    private val prefix=Regex("""(?i)^\s*(?:\[(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\]|(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[:|])""")
    private fun explicit(value:String):String? {
        val c=prefix.find(value)?.groupValues?.drop(1)?.firstOrNull{it.isNotBlank()}?.uppercase(Locale.ROOT)?:return null
        return when(c){"GER"->"DE";"ITA"->"IT";"ENG","UK","US"->"EN";else->c}
    }
    fun sameProgramme(a:EpgItem?,b:EpgItem):Boolean =
        a!=null && a.start==b.start && a.end==b.end &&
            V1104MovieIndex.key(a.title)==V1104MovieIndex.key(b.title)
    fun language(station:String,category:String,device:String):String =
        explicit(station)?:explicit(category)?:device.uppercase(Locale.ROOT)
}
