package de.epimediahub.app.ui

import android.os.SystemClock
import androidx.lifecycle.Lifecycle
import androidx.media3.common.C
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import de.epimediahub.app.MainViewModel

/** Runs on the player's main looper. One observer per attempt, no secondary player or probe. */
@OptIn(UnstableApi::class)
internal class V1100Monitor(
    private val vm: MainViewModel,
    private val route: V1100Route,
    private val player: ExoPlayer,
    private val lifecycle: Lifecycle,
    private val exhausted: (String) -> Unit
) {
    private val session = requireNotNull(route.session)
    private val attempt = requireNotNull(route.attempt)
    private val token = attempt.token
    private var done = false
    private var previous = 0
    private var dropped = 0
    private var rendered = 0
    private var windowMs = 0L
    private var started = false
    private var waitingError = false

    /** DisposableEffect runs after teardown of the old player's data sources. */
    fun start() {
        started = true
        val now = SystemClock.elapsedRealtime()
        if (!session.beginAfterRelease(attempt, now)) session.resume(token, now)
    }

    private fun ready(now: Long): Boolean {
        if (done || !started) return false
        if (!vm.v1100Current(route) || !lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED) ||
            !player.playWhenReady || player.playbackSuppressionReason != Player.PLAYBACK_SUPPRESSION_REASON_NONE ||
            !V122ActiveVideo.surfaceReady(player) || V192LiveModeHold.transitioning(now)) {
            session.suspend(token)
            windowMs = 0L
            return false
        }
        session.resume(token, now)
        return true
    }

    fun buffering(active: Boolean) {
        val now = SystemClock.elapsedRealtime()
        if (ready(now)) session.buffering(token, active, now)
    }

    fun frame() {
        val now = SystemClock.elapsedRealtime()
        if (ready(now)) session.frame(token, now)
    }

    fun error(code: Int? = null) {
        if (done || !started) return
        if (V161PlaybackRetryPolicy.providerBlocked(code)) {
            done = true
            session.close()
            exhausted("Der Anbieter hat die Wiedergabe abgelehnt. Bitte später erneut versuchen.")
            return
        }
        waitingError = true
        if (ready(SystemClock.elapsedRealtime())) handle(session.error(token))
    }

    private fun handle(decision: V1100StreamSession.Switch?) {
        if (decision == null || done) return
        done = true
        if (decision.next != null && vm.v1100Failover(route, decision.next)) return
        player.stop()
        exhausted("Sender momentan nicht verfügbar. Mit OK zur Senderliste.")
    }

    fun sample() {
        val now = SystemClock.elapsedRealtime()
        if (!ready(now)) return
        if (waitingError || player.playerError != null || player.playbackState == Player.STATE_ENDED) {
            handle(session.error(token))
            return
        }
        val buffering = player.playbackState == Player.STATE_BUFFERING
        session.buffering(token, buffering, now)
        val counters = player.videoDecoderCounters
        counters?.ensureUpdated()
        val out = counters?.renderedOutputBufferCount ?: 0
        val lost = counters?.droppedBufferCount ?: 0
        val audioOnly = counters == null && player.isPlaying &&
            player.currentTracks.isTypeSelected(C.TRACK_TYPE_AUDIO) &&
            !player.currentTracks.containsType(C.TRACK_TYPE_VIDEO)
        if (!buffering && (out > previous || audioOnly)) session.frame(token, now)
        previous = out
        if (buffering || out < rendered || lost < dropped) windowMs = 0L
        if (!buffering && (windowMs == 0L || now - windowMs >= 1600L)) {
            if (windowMs != 0L) handle(session.frameWindow(token, out - rendered, lost - dropped, now))
            windowMs = now
            rendered = out
            dropped = lost
        }
        handle(session.tick(token, now))
    }

    fun stop() {
        done = true
        session.suspend(token)
    }
}
