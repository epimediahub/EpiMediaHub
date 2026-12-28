package de.epimediahub.app.ui

/** User selects another stream of the identical already-authorized station.
 * Retain the original as last fallback; do not mark it as a failure. */
internal object V2100ManualStream {
    fun order(current:String, ranked:List<String>, allowed:Set<String>):List<String> {
        val eligible=ranked.filter { it.isNotBlank() && it in allowed }.distinct()
        val at=eligible.indexOf(current)
        if(at<0 || eligible.size<2) return emptyList()
        return (eligible.drop(at+1)+eligible.take(at)).take(3)+current
    }
}
