package app.loopvib.sound

import android.Manifest
import android.media.AudioRecord
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import androidx.media3.exoplayer.ExoPlayer
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.rule.GrantPermissionRule
import com.oney.WebRTCModule.WebRTCModuleOptions
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.webrtc.*
import org.webrtc.audio.JavaAudioDeviceModule
import java.io.File
import java.nio.ByteOrder
import kotlin.math.log10
import kotlin.math.sqrt

/** On a phone or an emulator: ./gradlew :loopvib-sound:connectedDebugAndroidTest */
@RunWith(AndroidJUnit4::class)
class SoundTest {
  @get:Rule val mic: GrantPermissionRule = GrantPermissionRule.grant(Manifest.permission.RECORD_AUDIO)
  private val inst = InstrumentationRegistry.getInstrumentation(); private val app = inst.targetContext

  @Test fun a_voice_note_comes_back_with_less_noise_and_the_same_length() {
    val src = File(app.cacheDir, "noisy.m4a"); inst.context.assets.open("noisy.m4a").use { i -> src.outputStream().use { i.copyTo(it) } }
    val out = File(app.cacheDir, "clean.m4a"); NoteCleaner.clean(src.path, out.path, 0.05f)
    val a = levels(src); val b = levels(out)
    assertTrue("gap before $a after $b", (b.second - b.first) > (a.second - a.first) + 10); assertEquals(a.third, b.third, 0.15)
  }
  @Test fun a_file_without_sound_leaves_nothing_behind() {
    val bad = File(app.cacheDir, "bad.m4a").apply { writeText("no") }; val out = File(app.cacheDir, "bad-out.m4a")
    try { NoteCleaner.clean(bad.path, out.path, 0f); fail("accepted") } catch (_: Exception) {}
    assertFalse(out.exists())
  }
  @Test fun the_equaliser_and_the_volume_start_and_stop() = inst.runOnMainSync {
    val p = ExoPlayer.Builder(app).build(); val t = Tuner(p)
    t.set(app, listOf(6, 4, 0, 0, 0), 1.5); t.set(app, listOf(0, 0, 0, 0, 0), 2.0); t.set(app, listOf(0, 0, 0, 0, 0), 1.0); t.release(); p.release()
  }
  @Test fun in_a_call_the_microphone_is_read_through_the_cleaner() {
    PeerConnectionFactory.initialize(PeerConnectionFactory.InitializationOptions.builder(app).createInitializationOptions())
    CallMic.install(app); CallMic.strong = true
    val adm = WebRTCModuleOptions.getInstance().audioDeviceModule as JavaAudioDeviceModule
    val f = PeerConnectionFactory.builder().setAudioDeviceModule(adm).createPeerConnectionFactory()
    lateinit var a: PeerConnection; lateinit var b: PeerConnection
    fun pc(to: () -> PeerConnection) = f.createPeerConnection(PeerConnection.RTCConfiguration(emptyList()), object : PeerConnection.Observer {
      override fun onIceCandidate(c: IceCandidate) { to().addIceCandidate(c) }
      override fun onSignalingChange(s: PeerConnection.SignalingState?) {} override fun onIceConnectionChange(s: PeerConnection.IceConnectionState?) {}
      override fun onIceConnectionReceivingChange(r: Boolean) {} override fun onIceGatheringChange(s: PeerConnection.IceGatheringState?) {}
      override fun onIceCandidatesRemoved(c: Array<out IceCandidate>?) {} override fun onAddStream(s: MediaStream?) {} override fun onRemoveStream(s: MediaStream?) {}
      override fun onDataChannel(d: DataChannel?) {} override fun onRenegotiationNeeded() {}
    })!!
    a = pc { b }; b = pc { a }
    a.addTrack(f.createAudioTrack("mic", f.createAudioSource(MediaConstraints())), listOf("s"))
    val offer = make { a.createOffer(it, MediaConstraints()) }; put { a.setLocalDescription(it, offer) }; put { b.setRemoteDescription(it, offer) }
    val answer = make { b.createAnswer(it, MediaConstraints()) }; put { b.setLocalDescription(it, answer) }; put { a.setRemoteDescription(it, answer) }
    val input = JavaAudioDeviceModule::class.java.getDeclaredField("audioInput").apply { isAccessible = true }.get(adm)!!
    val field = input.javaClass.getDeclaredField("audioRecord").apply { isAccessible = true }
    var rec: AudioRecord? = null
    for (i in 0 until 100) { rec = field.get(input) as AudioRecord?; if (rec?.javaClass?.simpleName == "CleanRecord") break; Thread.sleep(100) }
    assertEquals("CleanRecord", rec?.javaClass?.simpleName); Thread.sleep(1500)
    assertEquals(AudioRecord.RECORDSTATE_RECORDING, rec!!.recordingState)
    a.close(); b.close(); f.dispose()      // hanging up stops and releases both recorders without a crash
  }

  private fun make(run: (SdpObserver) -> Unit): SessionDescription { val q = java.util.concurrent.ArrayBlockingQueue<SessionDescription>(1)
    run(object : Sdp() { override fun onCreateSuccess(s: SessionDescription) { q.add(s) } }); return q.poll(10, java.util.concurrent.TimeUnit.SECONDS)!! }
  private fun put(run: (SdpObserver) -> Unit) { val l = java.util.concurrent.CountDownLatch(1); run(object : Sdp() { override fun onSetSuccess() { l.countDown() } }); assertTrue(l.await(10, java.util.concurrent.TimeUnit.SECONDS)) }
  private open class Sdp : SdpObserver { override fun onCreateSuccess(s: SessionDescription) {} override fun onSetSuccess() {} override fun onCreateFailure(e: String?) {} override fun onSetFailure(e: String?) {} }

  /** quiet level, loud level (dB, 50 ms windows) and seconds. */
  private fun levels(f: File): Triple<Double, Double, Double> {
    val ex = MediaExtractor().apply { setDataSource(f.path); selectTrack(0) }; val fmt = ex.getTrackFormat(0); val dec = MediaCodec.createDecoderByType(fmt.getString(MediaFormat.KEY_MIME)!!)
    dec.configure(fmt, null, null, 0); dec.start(); val info = MediaCodec.BufferInfo(); val all = ArrayList<Double>(); var fed = false
    val rate = fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE); val ch = fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT); val win = rate * ch / 20; var sum = 0.0; var n = 0; var total = 0L
    while (true) {
      if (!fed) dec.dequeueInputBuffer(10_000).let { if (it >= 0) { val k = ex.readSampleData(dec.getInputBuffer(it)!!, 0); if (k < 0) { dec.queueInputBuffer(it, 0, 0, 0, 4); fed = true } else { dec.queueInputBuffer(it, 0, k, ex.sampleTime, 0); ex.advance() } } }
      val o = dec.dequeueOutputBuffer(info, 10_000); if (o < 0) continue
      val s = dec.getOutputBuffer(o)!!.order(ByteOrder.nativeOrder()).asShortBuffer(); for (i in 0 until info.size / 2) { val v = s.get(i) / 32768.0; sum += v * v; total++; if (++n == win) { all += 20 * log10(sqrt(sum / win) + 1e-7); sum = 0.0; n = 0 } }
      dec.releaseOutputBuffer(o, false); if (info.flags and 4 != 0) break
    }
    dec.stop(); dec.release(); ex.release(); all.sort(); return Triple(all[all.size / 10], all[all.size * 9 / 10], total.toDouble() / ch / rate)
  }
}
