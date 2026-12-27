package de.epimediahub.app.ui
import android.content.Context
import de.epimediahub.app.model.PlaylistProfile
import de.epimediahub.app.data.V132PlaylistExpiryRepository
internal object V1103PlaylistTrust {
    private fun prefs(c:Context)=c.applicationContext.getSharedPreferences("epi_epg_trust_v1103",Context.MODE_PRIVATE)
    private fun key(p:PlaylistProfile)=V132PlaylistExpiryRepository.identity(p)
    fun enabled(c:Context,p:PlaylistProfile)=prefs(c).getBoolean(key(p),p.name.trim().equals("IPTV THE BEST",true))
    fun set(c:Context,p:PlaylistProfile,value:Boolean){prefs(c).edit().putBoolean(key(p),value).apply()}
}
