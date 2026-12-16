package app.loopvib.sound

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTimestamp
import android.media.MediaRecorder
import android.util.Log
import com.oney.WebRTCModule.WebRTCModuleOptions
import org.webrtc.audio.JavaAudioDeviceModule
import java.nio.ByteBuffer

/**
 * Strong voice clean-up in calls. WebRTC has no hook for the microphone's samples, so when its recording thread starts (before its first read)
 * its AudioRecord is replaced by one that reads from the real one and cleans what it read. If anything is not as expected, nothing is replaced
 * and the call goes on with the phone's own noise suppression.
 */
object CallMic {
  @Volatile var strong = false
  @Volatile var installed = false; private set
  private const val TAG = "LoopvibSound"

  private fun kept(context: Context) = context.getSharedPreferences("loopvib-sound", Context.MODE_PRIVATE)
  /** Strong was on at the last call: the microphone part is put in at the next start of the app, before react-native-webrtc reads it. */
  fun wanted(context: Context): Boolean = kept(context).getBoolean("strong", false)
  fun want(context: Context, on: Boolean) { if (wanted(context) != on) kept(context).edit().putBoolean("strong", on).apply() }

  fun install(context: Context) {
    if (!VoiceCleaner.works) return
    var adm: JavaAudioDeviceModule? = null
    adm = JavaAudioDeviceModule.builder(context).setEnableVolumeLogger(false).setInputSampleRate(48000)   // RNNoise needs 48 kHz; Android converts where the microphone has another rate
      .setAudioRecordStateCallback(object : JavaAudioDeviceModule.AudioRecordStateCallback {
        override fun onWebRtcAudioRecordStart() { if (strong) adm?.let(::wrap) }
        override fun onWebRtcAudioRecordStop() {}
      }).createAudioDeviceModule()
    WebRTCModuleOptions.getInstance().audioDeviceModule = adm; installed = true
  }

  private fun wrap(adm: JavaAudioDeviceModule) {
    try {
      val input = JavaAudioDeviceModule::class.java.getDeclaredField("audioInput").apply { isAccessible = true }.get(adm) ?: return
      val field = input.javaClass.getDeclaredField("audioRecord").apply { isAccessible = true }
      val real = field.get(input) as? AudioRecord ?: return
      if (real is CleanRecord || real.sampleRate != 48000 || real.channelCount != 1 || real.audioFormat != AudioFormat.ENCODING_PCM_16BIT) return
      field.set(input, CleanRecord(real))
    } catch (e: Throwable) { Log.w(TAG, "strong clean-up is not available in this call", e) }
  }
}

@SuppressLint("MissingPermission")   // a call is already recording when this is made
private class CleanRecord(private val real: AudioRecord) : AudioRecord(MediaRecorder.AudioSource.VOICE_COMMUNICATION, 48000, AudioFormat.CHANNEL_IN_MONO,
  AudioFormat.ENCODING_PCM_16BIT, getMinBufferSize(48000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)) {
  private val cleaner = VoiceCleaner()
  override fun read(audioBuffer: ByteBuffer, sizeInBytes: Int): Int {
    val n = real.read(audioBuffer, sizeInBytes)
    if (n > 0 && CallMic.strong) cleaner.clean(audioBuffer, n, 0.05f)
    return n
  }
  override fun getRecordingState() = real.recordingState
  override fun getState() = real.state
  override fun getAudioSessionId() = real.audioSessionId
  override fun getTimestamp(outTimestamp: AudioTimestamp, timebase: Int) = real.getTimestamp(outTimestamp, timebase)
  override fun setPreferredDevice(deviceInfo: AudioDeviceInfo?) = real.setPreferredDevice(deviceInfo)
  override fun startRecording() = real.startRecording()
  override fun stop() = real.stop()
  override fun release() { real.release(); cleaner.close(); super.release() }
}
