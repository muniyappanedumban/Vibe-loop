package app.loopvib.tv

import android.content.Context
import androidx.mediarouter.media.MediaRouteSelector
import androidx.mediarouter.media.MediaRouter
import com.google.android.gms.cast.MediaInfo
import com.google.android.gms.cast.MediaLoadRequestData
import com.google.android.gms.cast.MediaMetadata
import com.google.android.gms.cast.MediaSeekOptions
import com.google.android.gms.cast.MediaStatus
import com.google.android.gms.cast.framework.CastContext
import com.google.android.gms.cast.framework.CastSession
import com.google.android.gms.cast.framework.SessionManagerListener
import com.google.android.gms.cast.framework.media.RemoteMediaClient
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability
import expo.modules.kotlin.Promise
import expo.modules.kotlin.exception.CodedException
import expo.modules.kotlin.functions.Queues
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import java.util.concurrent.Executors

/** A video on a TV with Chromecast. Nothing starts, and no TV is looked for, before the person presses "Play on a TV". Everything here runs on the main thread, as Cast asks. */
class LoopvibTvModule : Module() {
  private val context: Context get() = requireNotNull(appContext.reactContext).applicationContext
  private var cast: CastContext? = null
  private var client: RemoteMediaClient? = null
  private var looking = false

  private val router get() = MediaRouter.getInstance(context)
  private val found = object : MediaRouter.Callback() {
    override fun onRouteAdded(r: MediaRouter, i: MediaRouter.RouteInfo) = tellDevices()
    override fun onRouteRemoved(r: MediaRouter, i: MediaRouter.RouteInfo) = tellDevices()
    override fun onRouteChanged(r: MediaRouter, i: MediaRouter.RouteInfo) = tellDevices()
  }
  private fun selector(): MediaRouteSelector? = cast?.mergedSelector
  private fun devices() = selector()?.let { s -> router.routes.filter { !it.isDefault && it.isEnabled && it.matchesSelector(s) } } ?: emptyList()
  private fun tellDevices() = sendEvent("onDevices", mapOf("devices" to devices().map { mapOf("id" to it.id, "name" to it.name) }))

  private val sessions = object : SessionManagerListener<CastSession> {
    override fun onSessionStarting(s: CastSession) {}
    override fun onSessionStarted(s: CastSession, id: String) = joined(s)
    override fun onSessionStartFailed(s: CastSession, error: Int) = sendEvent("onSession", mapOf("device" to null, "failed" to true))
    override fun onSessionEnding(s: CastSession) {}
    override fun onSessionEnded(s: CastSession, error: Int) = left()
    override fun onSessionResuming(s: CastSession, id: String) {}
    override fun onSessionResumed(s: CastSession, wasSuspended: Boolean) = joined(s)
    override fun onSessionResumeFailed(s: CastSession, error: Int) = left()
    override fun onSessionSuspended(s: CastSession, reason: Int) {}
  }
  private val status = object : RemoteMediaClient.Callback() { override fun onStatusUpdated() = tellState() }
  private val progress = RemoteMediaClient.ProgressListener { _, _ -> tellState() }

  private fun joined(s: CastSession) {
    drop(); client = s.remoteMediaClient?.also { it.registerCallback(status); it.addProgressListener(progress, 1000) }
    sendEvent("onSession", mapOf("device" to (s.castDevice?.friendlyName ?: "TV"), "failed" to false))
  }
  private fun drop() { client?.let { it.unregisterCallback(status); it.removeProgressListener(progress) }; client = null }
  private fun left() { drop(); sendEvent("onSession", mapOf("device" to null, "failed" to false)) }
  private fun tellState() {
    val c = client ?: return; val m = c.mediaStatus ?: return
    val state = when (m.playerState) {
      MediaStatus.PLAYER_STATE_PLAYING -> "playing"
      MediaStatus.PLAYER_STATE_PAUSED -> "paused"
      MediaStatus.PLAYER_STATE_BUFFERING, MediaStatus.PLAYER_STATE_LOADING -> "loading"
      else -> when (m.idleReason) { MediaStatus.IDLE_REASON_FINISHED -> "ended"; MediaStatus.IDLE_REASON_ERROR -> "error"; else -> "idle" }
    }
    sendEvent("onState", mapOf("state" to state, "key" to c.mediaInfo?.contentId, "position" to c.approximateStreamPosition / 1000.0, "length" to maxOf(0L, c.streamDuration) / 1000.0))
  }

  private fun look() {
    val s = selector() ?: return
    if (!looking) { looking = true; router.addCallback(s, found, MediaRouter.CALLBACK_FLAG_REQUEST_DISCOVERY) }
    tellDevices()
  }
  private fun stopLooking() { if (looking) { looking = false; router.removeCallback(found) } }

  override fun definition() = ModuleDefinition {
    Name("LoopvibTv")
    Events("onDevices", "onSession", "onState")
    Function("can") { try { GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(context) == ConnectionResult.SUCCESS } catch (_: Throwable) { false } }
    AsyncFunction("look") { done: Promise ->
      if (cast != null) { look(); done.resolve(null) }
      else try {
        val thread = Executors.newSingleThreadExecutor()
        CastContext.getSharedInstance(context, thread).addOnCompleteListener { t ->
          thread.shutdown()
          if (!t.isSuccessful) done.reject(CodedException("NO_CAST", "Cast is not available", t.exception))
          else { if (cast == null) { cast = t.result; t.result.sessionManager.addSessionManagerListener(sessions, CastSession::class.java) }; look(); done.resolve(null) }
        }
      } catch (e: Throwable) { done.reject(CodedException("NO_CAST", "Cast is not available", e)) }
    }.runOnQueue(Queues.MAIN)
    AsyncFunction("stopLooking") { stopLooking() }.runOnQueue(Queues.MAIN)
    AsyncFunction("pick") { id: String -> val r = devices().firstOrNull { it.id == id }; r?.select(); r != null }.runOnQueue(Queues.MAIN)
    AsyncFunction("load") { url: String, type: String, title: String, at: Double ->
      val c = client
      if (c == null) false else {
        val words = MediaMetadata(if (type.startsWith("audio/")) MediaMetadata.MEDIA_TYPE_MUSIC_TRACK else MediaMetadata.MEDIA_TYPE_MOVIE).apply { putString(MediaMetadata.KEY_TITLE, title) }
        val info = MediaInfo.Builder(url).setStreamType(MediaInfo.STREAM_TYPE_BUFFERED).setContentType(type).setMetadata(words).build()
        c.load(MediaLoadRequestData.Builder().setMediaInfo(info).setAutoplay(true).setCurrentTime((at * 1000).toLong()).build()); true
      }
    }.runOnQueue(Queues.MAIN)
    AsyncFunction("play") { client?.play(); Unit }.runOnQueue(Queues.MAIN)
    AsyncFunction("pause") { client?.pause(); Unit }.runOnQueue(Queues.MAIN)
    AsyncFunction("seek") { to: Double -> client?.seek(MediaSeekOptions.Builder().setPosition((to * 1000).toLong()).build()); Unit }.runOnQueue(Queues.MAIN)
    AsyncFunction("louder") { by: Double -> cast?.sessionManager?.currentCastSession?.let { it.volume = (it.volume + by).coerceIn(0.0, 1.0) }; Unit }.runOnQueue(Queues.MAIN)
    AsyncFunction("stop") { stopLooking(); cast?.sessionManager?.endCurrentSession(true); Unit }.runOnQueue(Queues.MAIN)
    OnDestroy {
      try { val c = cast; android.os.Handler(android.os.Looper.getMainLooper()).post { stopLooking(); drop(); c?.sessionManager?.removeSessionManagerListener(sessions, CastSession::class.java) } } catch (_: Throwable) {}
    }
  }
}
