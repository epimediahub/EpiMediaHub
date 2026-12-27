package de.epimediahub.app.data

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/** Only explicitly confirmed, allowlisted incident reports. Pairing changes erase
 * pending data; no token, media name, URL or free-text log is stored. */
internal class V2100CareQueue(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("epicare_pending_v1", Context.MODE_PRIVATE)
    private fun read(token: String, now: Long): List<JSONObject> {
        val owner = V2100CareProtocol.audience(token)
        if (prefs.getString("owner",null) != owner) {
            prefs.edit().clear().putString("owner",owner).commit()
            return emptyList()
        }
        val a = runCatching { JSONArray(prefs.getString("queue","[]")) }.getOrElse { JSONArray() }
        return (0 until minOf(a.length(),12)).mapNotNull { i ->
            a.optJSONObject(i)?.takeIf { it.optLong("created") in (now-86400)..now && it.optJSONObject("report") != null }
        }
    }
    private fun save(items: List<JSONObject>) = prefs.edit().putString("queue",JSONArray(items).toString()).commit()
    @Synchronized fun clear() { prefs.edit().clear().commit() }
    @Synchronized fun pending(token: String, now: Long): List<JSONObject> {
        val list = read(token,now)
        save(list)
        return list.map { it.getJSONObject("report") }
    }
    @Synchronized fun add(token: String, now: Long, report: JSONObject): Boolean {
        val list = read(token,now)
        if (list.any { it.getJSONObject("report").optString("id") == report.optString("id") }) return true
        if (list.size >= 12) return false
        return save(list + JSONObject().put("created",now).put("report",report))
    }
    @Synchronized fun delivered(token: String, now: Long, id: String) {
        if (prefs.getString("owner",null) != V2100CareProtocol.audience(token)) return
        save(read(token,now).filter { it.getJSONObject("report").optString("id") != id })
    }
}
