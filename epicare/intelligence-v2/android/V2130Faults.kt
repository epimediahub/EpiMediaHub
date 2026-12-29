package de.epimediahub.app.data

import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** No error message, URL or media identity leaves the device. Auth/permission,
 * cancellation and confirmed upstream outages are never treated as local faults. */
internal class V2130HttpFailure(val status:Int):IllegalStateException("Catalogue HTTP "+status)
internal object V2130Faults {
    fun catalogue(error:Throwable):String? {
        val chain=generateSequence(error){it.cause?.takeUnless{cause->cause===it}}.take(12).toList()
        if(chain.any{it is kotlinx.coroutines.CancellationException || it is V2130ProviderUnavailable ||
            (it is V2130HttpFailure && it.status in 400..499)})return null
        return when {
            chain.any{it is UnknownHostException || it is ConnectException || it is SocketTimeoutException}->"network"
            chain.any{it is V2130HttpFailure && it.status in 500..599 || it is org.json.JSONException || it is android.database.sqlite.SQLiteException}->"playlist"
            else->null
        }
    }
}
