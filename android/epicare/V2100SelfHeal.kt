package de.epimediahub.app.ui

import android.os.SystemClock
import de.epimediahub.app.data.V2100CareProtocol
import de.epimediahub.app.data.V2100Command
import java.util.UUID

/** Only confirmed app metadata failures are eligible for a deferred, bounded
 * refresh. No provider login retries, streams, app restart, or deletion of disk
 * snapshots. The executor must still check idle and currently paired state. */
internal object V2100SelfHeal {
    private var owner=""
    private var enabled=false
    private var pending:String?=null
    private var lastAttempt:Long?=null
    @Synchronized fun configure(token:String?,allow:Boolean){
        val hash=token?.let{V2100CareProtocol.audience(it)}.orEmpty()
        if(hash!=owner){pending=null;lastAttempt=null}
        owner=hash;enabled=allow && hash.isNotEmpty()
        if(!enabled)pending=null
    }
    @Synchronized fun failure(action:String){
        if(!enabled || action !in setOf("refresh_epg","refresh_vod","refresh_playlist"))return
        if(pending==null)pending=action
    }
    @Synchronized fun next(token:String):V2100Command? {
        if(!enabled || owner!=V2100CareProtocol.audience(token))return null
        val now=SystemClock.elapsedRealtime()
        if(lastAttempt?.let{now-it<20*60*1000}==true)return null
        val action=pending?:return null
        pending=null;lastAttempt=now
        return V2100Command(UUID.randomUUID().toString().replace("-",""),action,null,System.currentTimeMillis()/1000+60)
    }
}
