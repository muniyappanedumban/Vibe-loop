package app.loopvib.sound

import java.nio.ByteBuffer

/** One RNNoise state: 16-bit mono at 48 kHz, whole 10 ms frames. Used from one thread. */
class VoiceCleaner : AutoCloseable {
  private var p = make()
  fun clean(buf: ByteBuffer, bytes: Int, keep: Float) { if (p != 0L) direct(p, buf, bytes, keep) }
  fun clean(pcm: ShortArray, n: Int, keep: Float) { if (p != 0L) array(p, pcm, n, keep) }
  override fun close() { if (p != 0L) drop(p); p = 0L }

  private external fun make(): Long
  private external fun drop(p: Long)
  private external fun direct(p: Long, buf: ByteBuffer, bytes: Int, keep: Float)
  private external fun array(p: Long, a: ShortArray, n: Int, keep: Float)

  companion object {
    /** false on a phone where the library did not load: every caller then leaves the sound as it is. */
    val works: Boolean by lazy { try { System.loadLibrary("loopvibsound"); true } catch (_: Throwable) { false } }
  }
}
