package de.epimediahub.app.data

import android.util.Base64
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.Signature

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28])
class V2100CareProtocolTest {
    companion object {
        private val keys:KeyPair by lazy { KeyPairGenerator.getInstance("RSA").apply { initialize(3072) }.generateKeyPair() }
        private val other:KeyPair by lazy { KeyPairGenerator.getInstance("RSA").apply { initialize(3072) }.generateKeyPair() }
        private const val now=1800000000L
        private const val token="mock-paired-device-token"
        private fun b64(value:ByteArray)=Base64.encodeToString(value,Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
        private fun body(issued:Long=now,expires:Long=now+30):JSONObject =
            JSONObject().put("v",1).put("key_id",V2100CareProtocol.hash(keys.public.encoded).take(32))
                .put("kind","snapshot").put("aud",V2100CareProtocol.audience(token)).put("issued",issued).put("expires",expires)
                .put("payload",JSONObject().put("flags",JSONObject().also { f -> V2100CareProtocol.flags.forEach { f.put(it,it=="support") } })
                    .put("revision",1).put("config",JSONObject()))
        private fun sign(body:JSONObject):JSONObject {
            val bytes=body.toString().toByteArray(Charsets.UTF_8)
            val signature=Signature.getInstance("SHA256withRSA").run { initSign(keys.private);update(bytes);sign() }
            return JSONObject().put("body",b64(bytes)).put("signature",b64(signature))
        }
        private fun verify(env:JSONObject, pin:String=b64(keys.public.encoded),aud:String=token,kind:String="snapshot") =
            V2100CareProtocol.verify(env,pin,aud,kind,now)
    }
    @Test fun signedSnapshot() {
        val lease=verify(sign(body()))
        assertNotNull(lease)
        assertTrue((lease!!.payload as JSONObject).getJSONObject("flags").getBoolean("support"))
    }
    @Test fun rejectsWrongKeyAudienceAndKind() {
        val env=sign(body())
        assertNull(verify(env,pin=b64(other.public.encoded)))
        assertNull(verify(env,aud="other-token"))
        assertNull(verify(env,kind="commands"))
        assertNull(verify(env,pin=""))
    }
    @Test fun rejectsTamperedBodyAndSignature() {
        val env=sign(body())
        assertNull(verify(env.put("body",b64(body().put("revision",10).toString().toByteArray()))))
        assertNull(verify(sign(body()).put("signature","ABCD")))
    }
    @Test fun rejectsExpiredFutureAndOversizedLease() {
        assertNull(verify(sign(body(now-30,now))))
        assertNull(verify(sign(body(now+6,now+30))))
        assertNull(verify(sign(body(now,now+46))))
    }
    @Test fun rejectsMalformedFlags() {
        val b=body()
        b.getJSONObject("payload").getJSONObject("flags").put("support","true")
        assertNull(verify(sign(b)))
    }
}
