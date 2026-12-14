package app.loopvib.sound

import android.content.Context
import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import expo.modules.kotlin.exception.CodedException
import expo.modules.kotlin.functions.Queues
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import expo.modules.video.player.VideoPlayer
import java.io.File
import java.util.WeakHashMap

class LoopvibSoundModule : Module() {
  private val context: Context get() = requireNotNull(appContext.reactContext).applicationContext
  private val audio get() = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
  private val tuners = WeakHashMap<VideoPlayer, Tuner>()
  private var last: String? = null
  private val watcher = object : AudioDeviceCallback() {
    override fun onAudioDevicesAdded(d: Array<out AudioDeviceInfo>) = tell()
    override fun onAudioDevicesRemoved(d: Array<out AudioDeviceInfo>) = tell()
  }

  private fun headset(): String {
    val t = audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).map { it.type }
    return when {
      t.any { it in WIRED } -> "wired"
      t.any { it in BLUETOOTH } -> "bluetooth"
      else -> "none"
    }
  }
  private fun tell() { val now = headset(); if (now != last) { last = now; sendEvent("onHeadset", mapOf("headset" to now)) } }

  override fun definition() = ModuleDefinition {
    Name("LoopvibSound")
    Events("onHeadset")
    OnCreate { try { if (CallMic.wanted(context)) CallMic.install(context) } catch (_: Throwable) {} }   // only for somebody who chose Strong while it is allowed: for everyone else calls use react-native-webrtc's own audio, untouched
    OnStartObserving { last = headset(); audio.registerAudioDeviceCallback(watcher, Handler(Looper.getMainLooper())) }
    OnStopObserving { audio.unregisterAudioDeviceCallback(watcher) }
    OnDestroy { try { audio.unregisterAudioDeviceCallback(watcher) } catch (_: Throwable) {} }

    Function("can") { mapOf("watch" to true, "calls" to VoiceCleaner.works, "notes" to VoiceCleaner.works, "micModes" to false) }
    Function("headset") { headset() }
    Function("setStrong") { on: Boolean -> CallMic.strong = on; CallMic.want(context, on) }
    Function("strongReady") { CallMic.installed }
    Function("openMicModes") { false }
    AsyncFunction("tune") { player: VideoPlayer, gains: List<Int>, volume: Double ->
      if (gains.size == 5) tuners.getOrPut(player) { Tuner(player.player) }.set(context, gains.map { it.coerceIn(-8, 8) }, volume)
    }.runOnQueue(Queues.MAIN)
    AsyncFunction("untune") { player: VideoPlayer -> tuners.remove(player)?.release(); Unit }.runOnQueue(Queues.MAIN)
    AsyncFunction("cleanNote") { uri: String, keep: Double ->
      if (!VoiceCleaner.works) throw CodedException("Voice clean-up is not available on this phone")
      val out = File(context.cacheDir, "clean-${System.nanoTime()}.m4a")
      NoteCleaner.clean(uri.removePrefix("file://").let(android.net.Uri::decode), out.path, keep.toFloat().coerceIn(0f, 1f)); "file://${out.path}"
    }
  }

  companion object {
    private val WIRED = setOf(AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_USB_HEADSET)
    private val BLUETOOTH = setOf(AudioDeviceInfo.TYPE_BLUETOOTH_A2DP, AudioDeviceInfo.TYPE_BLUETOOTH_SCO, 26 /* TYPE_BLE_HEADSET, Android 12 */)
  }
}
