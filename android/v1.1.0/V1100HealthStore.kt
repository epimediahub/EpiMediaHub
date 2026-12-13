package de.epimediahub.app.ui

import android.content.Context
import org.json.JSONObject

/** Device-local bounded persistence. Store opaque station/variant identifiers only, never URLs or credentials. */
internal class V1100HealthStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("v1100_stream_health", Context.MODE_PRIVATE)
    private fun key(station: String, variant: String) = "${station.length}:$station$variant"
    private fun decode(station: String, variant: String, raw: String?): V1100StreamHealth.Record? =
        runCatching {
            val j = JSONObject(raw ?: return null)
            V1100StreamHealth.Record(station, variant, j.getInt("ok"),j.getInt("fail"),
                j.getInt("streak"),j.getLong("updated"),j.getLong("retry"))
        }.getOrNull()
    @Synchronized fun read(station: String, variants: List<String>): List<V1100StreamHealth.Record> =
        variants.distinct().mapNotNull { decode(station,it,prefs.getString(key(station,it),null)) }
    @Synchronized fun record(station: String, variant: String, stable: Boolean, now: Long) {
        require(station.isNotBlank() && variant.isNotBlank())
        val k = key(station,variant)
        val old = decode(station,variant,prefs.getString(k,null))
        val r = if (stable) V1100StreamHealth.successful(old,station,variant,now)
            else V1100StreamHealth.failed(old,station,variant,now)
        val editor = prefs.edit()
        val entries = prefs.all.mapNotNull { (id,value) ->
            if (id == k) null else id to runCatching {
                JSONObject(value as String).getLong("updated")
            }.getOrDefault(-1)
        }
        val fresh = entries.filter { (_,t) -> t in 0..now && now-t <= V1100StreamHealth.STALE_MS }
            .sortedByDescending { it.second }.take(1999).map { it.first }.toSet()
        entries.filter { it.first !in fresh }.forEach { editor.remove(it.first) }
        editor.putString(k, JSONObject().put("ok",r.successes).put("fail",r.failures)
            .put("streak",r.streak).put("updated",r.updatedAt).put("retry",r.retryAfter).toString()).apply()
    }
}
