package de.epimediahub.app.data

import android.util.Base64
import org.json.JSONObject
import org.json.JSONArray
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Signature
import java.security.interfaces.RSAPublicKey
import java.security.spec.X509EncodedKeySpec

internal data class V2100Lease(val payload: Any, val expires: Long)

internal object V2100CareProtocol {
    val flags = setOf("support","remote","self_heal","monitor","manual_stream","recovery","setup","trusted_helper","staged_updates")
    val issues = listOf("picture_stutter","no_picture","no_audio","av_sync","live_unavailable","epg_wrong","vod_unavailable","subtitle","vpn","app_error","other","setup","device_swap")
    private val urlPattern = Regex("[A-Za-z0-9_-]+")
    fun hash(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it.toInt() and 255) }
    fun audience(token: String) = hash(token.toByteArray(Charsets.UTF_8))
    private fun decode(s: String, max: Int): ByteArray {
        require(s.length in 1..max && urlPattern.matches(s))
        val data = Base64.decode(s, Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
        require(Base64.encodeToString(data, Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP) == s)
        return data
    }
    private fun number(o: JSONObject, field: String): Long {
        val n = o.get(field)
        require(n is Int || n is Long)
        return (n as Number).toLong()
    }
    fun verify(envelope: JSONObject, keyPin: String, token: String, kind: String, now: Long): V2100Lease? =
        runCatching {
            require(kind in setOf("snapshot","commands","claim") && token.isNotBlank())
            require(envelope.keys().asSequence().toSet() == setOf("body","signature"))
            val der = decode(keyPin, 4096)
            val key = KeyFactory.getInstance("RSA").generatePublic(X509EncodedKeySpec(der)) as RSAPublicKey
            require(key.modulus.bitLength() >= 3072)
            val body = decode(envelope.getString("body"), 65536)
            require(body.size <= 49152)
            val sig = decode(envelope.getString("signature"), 2048)
            require(Signature.getInstance("SHA256withRSA").run { initVerify(key); update(body); verify(sig) })
            val json = JSONObject(body.toString(Charsets.UTF_8))
            require(json.keys().asSequence().toSet() == setOf("v","key_id","kind","aud","issued","expires","payload"))
            require(number(json, "v") == 1L && json.getString("key_id") == hash(der).take(32))
            require(json.getString("kind") == kind && json.getString("aud") == audience(token))
            val issued = number(json,"issued")
            val expires = number(json,"expires")
            require(issued in (now-45)..(now+5) && expires > now && expires-issued in 1..45)
            val payload = json.get("payload")
            if (kind == "snapshot") {
                require(payload is JSONObject)
                val f = payload.getJSONObject("flags")
                require(f.keys().asSequence().toSet() == flags)
                require(flags.all { f.get(it) is Boolean })
                require(payload.get("config") is JSONObject && number(payload,"revision") >= 0)
            } else if (kind == "commands") {
                require(payload is JSONArray && payload.length() <= 3)
            } else require(payload is JSONObject)
            V2100Lease(payload, expires)
        }.getOrNull()
}
