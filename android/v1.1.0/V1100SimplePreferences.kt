package de.epimediahub.app.ui

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import de.epimediahub.app.data.SetupCodeProvisioning
import org.json.JSONObject

internal object V1100SimplePreferences {
    private fun prefs(context: Context) =
        context.applicationContext.getSharedPreferences("epimedia_simple_mode", Context.MODE_PRIVATE)

    private fun read(p: SharedPreferences) = V1100Mode(
        p.getBoolean("enabled", false), p.getString("policy", "local") ?: "local", p.getLong("revision", -1L)
    )

    fun enabled(context: Context) = read(prefs(context)).enabled

    // Independent override: old senior installations retain automatic failover,
    // normal mode is opt-in. An explicit choice also permits disabling it in senior mode.
    fun smartEnabled(context: Context): Boolean = prefs(context).getBoolean("smart_stream", enabled(context))
    fun setSmartEnabled(context: Context, enabled: Boolean) {
        prefs(context).edit().putBoolean("smart_stream", enabled).apply()
    }
    @Composable fun observeSmart(): Boolean {
        val context = LocalContext.current
        val p = prefs(context)
        var active by remember(p) { mutableStateOf(smartEnabled(context)) }
        DisposableEffect(p) {
            val listener = SharedPreferences.OnSharedPreferenceChangeListener { _, _ -> active = smartEnabled(context) }
            p.registerOnSharedPreferenceChangeListener(listener)
            active = smartEnabled(context)
            onDispose { p.unregisterOnSharedPreferenceChangeListener(listener) }
        }
        return active
    }

    @Synchronized fun setEnabled(context: Context, enabled: Boolean) {
        val p = prefs(context)
        if (!read(p).managed) p.edit().putBoolean("enabled", enabled).apply()
    }

    @Synchronized fun resetRemote(context: Context) {
        prefs(context).edit().remove("policy").remove("revision").apply()
    }

    /** Called by the paired foreground and worker sync on IO. No additional polling. */
    @Synchronized fun sync(context: Context, token: String, remote: JSONObject?): JSONObject? {
        if (remote == null || token != SetupCodeProvisioning.sessionToken(context)) return null
        val p = prefs(context)
        val before = read(p)
        val state = before.receive(remote.optString("policy"), remote.optLong("revision", -1L))
        if (state.revision < 0) return null
        if (state != before && !p.edit().putString("policy", state.policy)
                .putLong("revision", state.revision).commit()) return null
        return JSONObject().put("revision", state.revision).put("enabled", state.enabled)
    }

    @Composable fun observe(): V1100Mode {
        val p = prefs(LocalContext.current)
        var mode by remember(p) { mutableStateOf(read(p)) }
        DisposableEffect(p) {
            val listener = SharedPreferences.OnSharedPreferenceChangeListener { _, _ -> mode = read(p) }
            p.registerOnSharedPreferenceChangeListener(listener)
            mode = read(p)
            onDispose { p.unregisterOnSharedPreferenceChangeListener(listener) }
        }
        return mode
    }
}
