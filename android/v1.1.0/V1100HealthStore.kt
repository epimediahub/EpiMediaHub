package de.epimediahub.app.ui

import android.content.Context
import org.json.JSONObject
import java.security.MessageDigest
import java.util.concurrent.Executors

/** Persist only opaque identifiers. Loading, eviction, JSON and writes never delay a tune. */
internal class V1100HealthStore(context: Context) {
    private val app = context.applicationContext
    private val prefs by lazy { app.getSharedPreferences("v1100_stream_health", Context.MODE_PRIVATE) }
    private val cache = java.util.concurrent.ConcurrentHashMap<String, V1100StreamHealth.Record>()
    companion object {
        private val writer = Executors.newSingleThreadExecutor { task ->
            Thread(task, "EpiStreamHistory").apply { isDaemon = true }
        }
    }

    private fun key(station: String, variant: String) = android.util.Base64.encodeToString(
        MessageDigest.getInstance("SHA-256").digest("${station.length}:$station$variant".toByteArray()),
        android.util.Base64.NO_WRAP or android.util.Base64.URL_SAFE)

    init {
        writer.execute {
            runCatching {
                val now = System.currentTimeMillis()
                prefs.all.forEach { (id, raw) ->
                    runCatching {
                        val j = JSONObject(raw as String)
                        val updated = j.getLong("updated")
                        if (updated in 0..now && now - updated <= V1100StreamHealth.STALE_MS)
                            cache[id] = V1100StreamHealth.Record("", "", j.getInt("ok"), j.getInt("fail"),
                                j.getInt("streak"), updated, j.getLong("retry"))
                    }
                }
            }
        }
    }

    fun read(station: String, variants: List<String>) = variants.mapNotNull { id ->
        cache[key(station, id)]?.copy(station = station, variant = id)
    }

    fun record(station: String, variant: String, stable: Boolean, now: Long) {
        writer.execute {
            runCatching {
                val k = key(station,variant)
                val old = cache[k]?.copy(station = station, variant = variant)
                val r = if (stable) V1100StreamHealth.successful(old,station,variant,now)
                    else V1100StreamHealth.failed(old,station,variant,now)
                cache[k] = r.copy(station = "", variant = "")
                val editor = prefs.edit()
                if (cache.size > 2000 || prefs.all.size > 2000) {
                    val keep = cache.entries.sortedByDescending { it.value.updatedAt }.take(1900).map { it.key }.toSet() + k
                    (prefs.all.keys + cache.keys).filterNot { it in keep }.forEach { cache.remove(it); editor.remove(it) }
                }
                editor.putString(k, JSONObject().put("ok",r.successes).put("fail",r.failures)
                    .put("streak",r.streak).put("updated",r.updatedAt).put("retry",r.retryAfter).toString()).apply()
            }
        }
    }
}
