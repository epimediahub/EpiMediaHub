package de.epimediahub.app.ui
import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext

internal object V1102Options {
    private fun prefs(c:Context)=c.applicationContext.getSharedPreferences("epimedia_smart_v1102",Context.MODE_PRIVATE)
    fun enabled(c:Context,key:String)=prefs(c).getBoolean(key,V1100SimplePreferences.enabled(c))
    fun set(c:Context,key:String,value:Boolean){prefs(c).edit().putBoolean(key,value).apply()}
    @Composable fun observe(key:String):Boolean {
        val c=LocalContext.current
        val senior=V1100SimplePreferences.observe().enabled
        val p=prefs(c)
        var override by remember(p,key){mutableStateOf(p.getBoolean(key,senior).takeIf{p.contains(key)})}
        DisposableEffect(p,key){
            val l=SharedPreferences.OnSharedPreferenceChangeListener{_,k->if(k==key)override=p.getBoolean(key,false).takeIf{p.contains(key)}}
            p.registerOnSharedPreferenceChangeListener(l)
            onDispose{p.unregisterOnSharedPreferenceChangeListener(l)}
        }
        return override?:senior
    }
    fun seen(c:Context)=prefs(c).getInt("guide_seen",0)
    fun request(c:Context){prefs(c).edit().putBoolean("guide_requested",true).apply()}
    fun finish(c:Context,version:Int){prefs(c).edit().putInt("guide_seen",version).putBoolean("guide_requested",false).apply()}
    @Composable fun requested():Boolean{
        val p=prefs(LocalContext.current)
        var value by remember(p){mutableStateOf(p.getBoolean("guide_requested",false))}
        DisposableEffect(p){
            val l=SharedPreferences.OnSharedPreferenceChangeListener{_,k->if(k=="guide_requested")value=p.getBoolean(k,false)}
            p.registerOnSharedPreferenceChangeListener(l)
            onDispose{p.unregisterOnSharedPreferenceChangeListener(l)}
        }
        return value
    }
}
