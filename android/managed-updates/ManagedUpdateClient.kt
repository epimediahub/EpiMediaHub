package de.epimediahub.app.data

import android.content.Context
import android.os.SystemClock
import de.epimediahub.app.BuildConfig
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** Uses only the existing authenticated pairing. No policy is persisted.
 * The campaign never supplies an APK URL or bypasses the verified updater. */
internal object ManagedUpdateClient {
    private const val PATH = "/v1/device/app-update"

    suspend fun fetch(context: Context, status: String = "checked", generation: String = ""): ManagedUpdateGrant? =
        withContext(Dispatchers.IO) {
            val token = SetupCodeProvisioning.sessionToken(context) ?: return@withContext null
            var connection: HttpURLConnection? = null
            try {
                val started = SystemClock.elapsedRealtime()
                val conn = (URL(SetupCodeProvisioning.PRODUCTION_BASE_URL + PATH).openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    instanceFollowRedirects = false
                    useCaches = false
                    connectTimeout = 3_000
                    readTimeout = 3_000
                    doOutput = true
                    setRequestProperty("Authorization", "Bearer $token")
                    setRequestProperty("Content-Type", "application/json")
                    setRequestProperty("Accept", "application/json")
                    setRequestProperty("Cache-Control", "no-store")
                }
                connection = conn
                val body = JSONObject().put("build", BuildConfig.VERSION_CODE)
                    .put("version", BuildConfig.VERSION_NAME).put("status", status)
                    .put("generation", generation).toString().toByteArray(Charsets.UTF_8)
                conn.setFixedLengthStreamingMode(body.size)
                conn.outputStream.use { it.write(body) }
                if (conn.responseCode != 200) return@withContext null
                val raw = conn.inputStream.bufferedReader().use { reader ->
                    val result = StringBuilder()
                    val buffer = CharArray(512)
                    while (true) {
                        val count = reader.read(buffer)
                        if (count < 0) break
                        result.append(buffer, 0, count)
                        if (result.length > 4096) return@withContext null
                    }
                    result.toString()
                }
                currentCoroutineContext().ensureActive()
                if (SetupCodeProvisioning.sessionToken(context) != token) return@withContext null
                val json = JSONObject(raw)
                val mode = json.optString("mode")
                val build = json.optInt("target_build", 0)
                val lease = json.optInt("lease_seconds", 0)
                val id = json.optString("generation")
                if (mode !in setOf("optional", "required") || build <= BuildConfig.VERSION_CODE ||
                    lease !in 1..45 || !id.matches(Regex("[a-f0-9]{32}"))) return@withContext null
                val grant = ManagedUpdateGrant(mode, build, id, started + lease * 1000L)
                if (SystemClock.elapsedRealtime() >= grant.expiresAtElapsed) null else grant
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                null // fail open; no cached mandatory policy
            } finally {
                connection?.disconnect()
            }
        }
}
