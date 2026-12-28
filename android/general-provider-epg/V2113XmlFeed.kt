package de.epimediahub.app.data

import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.PlaylistProfile
import org.xmlpull.v1.XmlPullParser
import org.xmlpull.v1.XmlPullParserFactory
import java.io.BufferedInputStream
import java.io.FilterInputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Locale
import java.util.TimeZone
import java.util.zip.GZIPInputStream

/** One bounded streaming metadata fetch, no playback and no redirect of credentials. */
internal object V2113XmlFeed {
    private const val MAX_BYTES = 96L * 1024 * 1024
    private const val MAX_ROWS = 50_000
    private val explicit = Regex("^[0-9]{14}\\s*[+-][0-9]{4}$")
    internal fun time(raw: String?): Long? {
        val value = raw?.trim() ?: return null
        if (!explicit.matches(value)) return null // never infer from device timezone
        val digits = value.replace(Regex("\\s+"), "")
        val hours = digits.substring(15,17).toInt()
        val minutes = digits.substring(17,19).toInt()
        if(hours > 14 || minutes >= 60 || hours == 14 && minutes != 0) return null
        return runCatching {
            SimpleDateFormat("yyyyMMddHHmmssZ",Locale.US).apply {
                isLenient = false; timeZone = TimeZone.getTimeZone("UTC")
            }.parse(digits)?.time?.div(1000)
        }.getOrNull()
    }
    private fun enc(value: String) = URLEncoder.encode(value,"UTF-8")
    fun fetch(profile: PlaylistProfile, wanted: Set<String>, check: () -> Unit): Map<String,List<EpgItem>> {
        val url = URL("${profile.server.trimEnd('/')}/xmltv.php?username=${enc(profile.username)}&password=${enc(profile.password)}")
        require(url.protocol == "https" || url.protocol == "http")
        val c = (url.openConnection() as HttpURLConnection).apply {
            connectTimeout = 12_000; readTimeout = 15_000; instanceFollowRedirects = false
            setRequestProperty("User-Agent","EpiMediaHub-Android")
            setRequestProperty("Accept-Encoding","gzip")
        }
        val deadline = System.nanoTime() + 105_000_000_000L
        try {
            check()
            if(c.responseCode !in 200..299) return emptyMap()
            BufferedInputStream(c.inputStream).use { raw ->
                raw.mark(2); val gzip = raw.read() == 0x1f && raw.read() == 0x8b; raw.reset()
                val plain = if(gzip) GZIPInputStream(raw) else raw
                val limited = object : FilterInputStream(plain) {
                    var bytes = 0L
                    fun count(n: Int): Int {
                        check()
                        if(n > 0) bytes += n
                        if(bytes > MAX_BYTES || System.nanoTime() > deadline) throw java.io.IOException("EPG feed limit")
                        return n
                    }
                    override fun read(): Int { val n = super.read(); count(if(n < 0) n else 1); return n }
                    override fun read(b: ByteArray, off: Int, len: Int): Int = count(super.read(b,off,len))
                }
                return limited.use { parse(it,wanted,System.currentTimeMillis()/1000,check) }
            }
        } finally { c.disconnect() }
    }
    internal fun parse(input: InputStream, wanted: Set<String>, now: Long, check: () -> Unit): Map<String,List<EpgItem>> {
        val parser = XmlPullParserFactory.newInstance().newPullParser().apply {
            setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL,false)
            setInput(input,null)
        }
        val out = mutableMapOf<String,MutableList<EpgItem>>()
        var total = 0
        var token = parser.eventType
        while(token != XmlPullParser.END_DOCUMENT) {
            check()
            if(token == XmlPullParser.DOCDECL) throw java.io.IOException("EPG DTD disallowed")
            if(token == XmlPullParser.START_TAG && parser.name == "programme") {
                val id = parser.getAttributeValue(null,"channel").orEmpty()
                val a = time(parser.getAttributeValue(null,"start"))
                val b = time(parser.getAttributeValue(null,"stop"))
                val accept = id.isNotBlank() && (wanted.isEmpty() || id in wanted) &&
                    a != null && b != null && b > a && b - a <= 7 * 86400L && b >= now - 36*3600 && a <= now + 30*3600
                val depth = parser.depth
                var name = ""; var desc = ""
                while(true) {
                    token = parser.next()
                    if(token == XmlPullParser.END_DOCUMENT) throw java.io.IOException("Incomplete XMLTV")
                    if(token == XmlPullParser.END_TAG && parser.depth == depth) break
                    if(accept && token == XmlPullParser.START_TAG && parser.depth == depth + 1) {
                        if(parser.name == "title" && name.isBlank()) name = parser.nextText().trim().take(512)
                        else if(parser.name == "desc" && desc.isBlank()) desc = parser.nextText().trim().take(512)
                    }
                }
                if(accept && name.isNotBlank()) {
                    if(++total > MAX_ROWS) throw java.io.IOException("EPG row limit")
                    out.getOrPut(id){mutableListOf()}.add(EpgItem(name,desc,a!!,b!!))
                }
            }
            token = parser.next()
        }
        return out.mapValues { V2113EpgPolicy.distinct(it.value) }
    }
}
