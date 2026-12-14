package app.loopvib.sound

import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaCodecInfo
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** A recorded voice note, cleaned on the phone: any sound file in, AAC (48 kHz, one channel) out. One small piece at a time, so a long note fits. */
object NoteCleaner {
  private const val RATE = 48000
  private const val WAIT = 10_000L

  fun clean(from: String, to: String, keep: Float) {
    val ex = MediaExtractor(); var dec: MediaCodec? = null; var enc: MediaCodec? = null; var mux: MediaMuxer? = null; var cleaner: VoiceCleaner? = null; var done = false
    try {
      ex.setDataSource(from)
      val track = (0 until ex.trackCount).firstOrNull { ex.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true } ?: error("No sound in this file")
      ex.selectTrack(track); val inFmt = ex.getTrackFormat(track)
      dec = MediaCodec.createDecoderByType(inFmt.getString(MediaFormat.KEY_MIME)!!).apply { configure(inFmt, null, null, 0); start() }
      val outFmt = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_AAC, RATE, 1).apply {
        setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC); setInteger(MediaFormat.KEY_BIT_RATE, 64_000); setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 16_384) }
      enc = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_AUDIO_AAC).apply { configure(outFmt, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE); start() }
      mux = MediaMuxer(to, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4); cleaner = VoiceCleaner()
      val sink = Sink(enc, mux); val voice = Voice(cleaner, keep, sink)
      val info = MediaCodec.BufferInfo(); var fed = false; var ended = false
      var rate = inFmt.getInteger(MediaFormat.KEY_SAMPLE_RATE); var ch = inFmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
      while (!ended) {
        if (!fed) dec.dequeueInputBuffer(WAIT).let { i -> if (i >= 0) {
          val n = ex.readSampleData(dec.getInputBuffer(i)!!, 0)
          if (n < 0) { dec.queueInputBuffer(i, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); fed = true } else { dec.queueInputBuffer(i, 0, n, ex.sampleTime, 0); ex.advance() } } }
        val o = dec.dequeueOutputBuffer(info, WAIT)
        if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { val f = dec.outputFormat; rate = f.getInteger(MediaFormat.KEY_SAMPLE_RATE); ch = f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
          if (f.containsKey(MediaFormat.KEY_PCM_ENCODING) && f.getInteger(MediaFormat.KEY_PCM_ENCODING) != AudioFormat.ENCODING_PCM_16BIT) error("Unknown sound format") }
        else if (o >= 0) {
          if (info.size > 0) { val b = dec.getOutputBuffer(o)!!; b.position(info.offset); b.limit(info.offset + info.size); voice.add(b.order(ByteOrder.nativeOrder()), rate, ch) }
          ended = info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0; dec.releaseOutputBuffer(o, false)
        }
      }
      voice.end(); sink.end(); done = true
    } finally {
      ex.release(); cleaner?.close()
      for (c in listOf(dec, enc)) try { c?.stop() } catch (_: Exception) {} finally { c?.release() }
      try { mux?.release() } catch (_: Exception) {}
      if (!done) File(to).delete()
    }
  }

  /** One channel, 48 kHz, frames of 480, cleaned. */
  private class Voice(val cleaner: VoiceCleaner, val keep: Float, val sink: Sink) {
    private val frame = ShortArray(480); private var n = 0; private var last = 0f; private var at = 0.0; private var first = true
    fun add(b: ByteBuffer, rate: Int, ch: Int) {
      val s = b.asShortBuffer(); val frames = s.remaining() / ch; val step = rate.toDouble() / RATE
      for (i in 0 until frames) {
        var sum = 0f; for (c in 0 until ch) sum += s.get(i * ch + c); val v = sum / ch
        if (first) { last = v; first = false }
        while (at < 1.0) { push((last + (v - last) * at.toFloat()).toInt().toShort()); at += step }
        at -= 1.0; last = v
      }
    }
    private fun push(v: Short) { frame[n++] = v; if (n == 480) { cleaner.clean(frame, 480, keep); sink.write(frame); n = 0 } }
    fun end() { if (n > 0) { while (n != 0) push(0) }; for (i in 0 until 480) push(0) }   // the last frame comes out one frame late
  }

  private class Sink(val enc: MediaCodec, val mux: MediaMuxer) {
    private val info = MediaCodec.BufferInfo(); private var track = -1; private var samples = 0L; private var over = false
    fun write(pcm: ShortArray) { input { b -> b.order(ByteOrder.nativeOrder()).asShortBuffer().put(pcm); pcm.size * 2 }; samples += pcm.size; drain(0) }
    fun end() { input(MediaCodec.BUFFER_FLAG_END_OF_STREAM) { 0 }; while (!over) drain(WAIT); mux.stop() }
    private fun input(flags: Int = 0, fill: (ByteBuffer) -> Int) {
      while (true) { val i = enc.dequeueInputBuffer(WAIT); if (i < 0) { drain(0); continue }
        val b = enc.getInputBuffer(i)!!; b.clear(); enc.queueInputBuffer(i, 0, fill(b), samples * 1_000_000 / RATE, flags); return }
    }
    private fun drain(wait: Long) {
      while (true) {
        val o = enc.dequeueOutputBuffer(info, wait)
        if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { track = mux.addTrack(enc.outputFormat); mux.start(); continue }
        if (o < 0) return
        if (info.size > 0 && info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG == 0) mux.writeSampleData(track, enc.getOutputBuffer(o)!!, info)
        if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) over = true
        enc.releaseOutputBuffer(o, false); if (over) return
      }
    }
  }
}
