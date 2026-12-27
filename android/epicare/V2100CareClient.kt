package de.epimediahub.app.data

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.StatFs
import de.epimediahub.app.BuildConfig
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import java.util.UUID

internal class V2100CareClient(context: Context, private val isTv: Boolean) {
    private val app = context.applicationContext
    val token: String? get() = SetupCodeProvisioning.sessionToken(app)?.takeIf { it.isNotBlank() }
    val platform: String get() = when {
        Build.MANUFACTURER.equals("Amazon",true) && isTv -> "fire_tv"
        isTv -> "android_tv"
        else -> "android_mobile"
    }
    private val pin = BuildConfig.EPICARE_KEY_DER_B64
    val configured get() = pin.isNotBlank()
    suspend fun request(expectedToken: String, action: String, payload: JSONObject = JSONObject()): JSONObject? =
        withContext(Dispatchers.IO) {
            if (!configured || token != expectedToken) return@withContext null
            var connection: HttpsURLConnection? = null
            try {
                val bytes = JSONObject().put("action", action).put("payload", payload).toString().toByteArray(Charsets.UTF_8)
                require(bytes.size <= 16384)
                val c = URL(SetupCodeProvisioning.PRODUCTION_BASE_URL + "/v1/device/epicare").openConnection() as HttpsURLConnection
                connection = c
                c.instanceFollowRedirects = false
                c.connectTimeout = 4000
                c.readTimeout = 4000
                c.requestMethod = "POST"
                c.doOutput = true
                c.setRequestProperty("Content-Type","application/json")
                c.setRequestProperty("Authorization","Bearer $expectedToken")
                c.setFixedLengthStreamingMode(bytes.size)
                c.outputStream.use { it.write(bytes) }
                if (c.responseCode != 200) return@withContext null
                val out = java.io.ByteArrayOutputStream()
                c.inputStream.use { input ->
                    val b = ByteArray(4096)
                    while (true) {
                        val n = input.read(b)
                        if (n < 0) break
                        if (out.size()+n > 131072) return@withContext null
                        out.write(b,0,n)
                    }
                }
                if (token != expectedToken) return@withContext null
                JSONObject(out.toString("UTF-8"))
            } catch (e: CancellationException) { throw e }
            catch (_: Exception) { null }
            finally { connection?.disconnect() }
        }
    suspend fun snapshot(expectedToken: String): V2100Lease? {
        val response = request(expectedToken,"hello",JSONObject().put("build",BuildConfig.VERSION_CODE)
            .put("version",BuildConfig.VERSION_NAME).put("platform",platform)) ?: return null
        return V2100CareProtocol.verify(response.optJSONObject("envelope") ?: return null,pin,expectedToken,"snapshot",System.currentTimeMillis()/1000)
    }
    suspend fun poll(expectedToken:String):Pair<V2100Lease,V2100Lease>? {
        val result=request(expectedToken,"poll")?:return null
        val now=System.currentTimeMillis()/1000
        val snapshot=V2100CareProtocol.verify(result.optJSONObject("envelope")?:return null,pin,expectedToken,"snapshot",now)?:return null
        val commands=V2100CareProtocol.verify(result.optJSONObject("commands")?:return null,pin,expectedToken,"commands",now)?:return null
        return snapshot to commands
    }
    suspend fun claim(expectedToken:String,id:String):V2100Lease? {
        val result=request(expectedToken,"claim",JSONObject().put("id",id))?:return null
        return V2100CareProtocol.verify(result.optJSONObject("envelope")?:return null,pin,expectedToken,"claim",System.currentTimeMillis()/1000)
    }
    fun diagnostic(playback:Boolean):JSONObject {
        val network = runCatching {
            val cm = app.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            val cap = cm.getNetworkCapabilities(cm.activeNetwork)
            when {
                cap == null -> "offline"
                cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
                cap.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) -> "ethernet"
                cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "mobile"
                else -> "unknown"
            }
        }.getOrDefault("unknown")
        val d = JSONObject().put("platform",platform).put("version",BuildConfig.VERSION_NAME)
            .put("build",BuildConfig.VERSION_CODE).put("network",network).put("playback",playback)
        runCatching { StatFs(app.filesDir.absolutePath).availableBytes / 1048576L }.getOrNull()?.let { d.put("free_mb",it.coerceIn(0,10000000).toInt()) }
        return d
    }
    fun newReport(issue:String,playback:Boolean):JSONObject {
        require(issue in V2100CareProtocol.issues)
        return JSONObject().put("id",UUID.randomUUID().toString().replace("-",""))
            .put("issue",issue).put("confirmed",true).put("diagnostic",diagnostic(playback))
    }
}
