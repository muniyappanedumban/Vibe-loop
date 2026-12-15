package app.loopvib.sound

import android.media.audiofx.Equalizer
import android.media.audiofx.LoudnessEnhancer
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.common.util.Util
import androidx.media3.exoplayer.ExoPlayer
import android.content.Context
import kotlin.math.log10
import kotlin.math.roundToInt

/** Equaliser and volume above normal for one player, with Android's own effects. Nothing is made while everything is at normal. */
class Tuner(private val player: ExoPlayer) {
  private var session = C.AUDIO_SESSION_ID_UNSET; private var eq: Equalizer? = null; private var loud: LoudnessEnhancer? = null

  @OptIn(UnstableApi::class)
  fun set(context: Context, gains: List<Int>, volume: Double) {
    if (gains.all { it == 0 } && volume <= 1.0) { release(); return }
    if (player.audioSessionId == C.AUDIO_SESSION_ID_UNSET) player.audioSessionId = Util.generateAudioSessionIdV21(context)
    if (player.audioSessionId != session) { release(); session = player.audioSessionId }
    val e = eq ?: Equalizer(0, session).also { eq = it }
    val (lo, hi) = e.bandLevelRange.let { it[0].toInt() to it[1].toInt() }
    for (b in 0 until e.numberOfBands) e.setBandLevel(b.toShort(), (gainAt(e.getCenterFreq(b.toShort()) / 1000.0, gains) * 100).roundToInt().coerceIn(lo, hi).toShort())
    e.enabled = true
    if (volume > 1.0) (loud ?: LoudnessEnhancer(session).also { loud = it }).apply { setTargetGain((20 * log10(volume.coerceAtMost(2.0)) * 100).roundToInt()); enabled = true }
    else { loud?.release(); loud = null }
  }
  fun release() { eq?.release(); eq = null; loud?.release(); loud = null; session = C.AUDIO_SESSION_ID_UNSET }

  companion object {
    private val HZ = doubleArrayOf(60.0, 170.0, 1000.0, 3000.0, 9000.0)   // the same five bands as the server (clear_sound.BANDS)
    /** The phone has its own bands: between two of ours the gain is in between, by octave. */
    fun gainAt(hz: Double, g: List<Int>): Double {
      if (hz <= HZ[0]) return g[0].toDouble()
      for (i in 1 until HZ.size) if (hz <= HZ[i]) { val t = log10(hz / HZ[i - 1]) / log10(HZ[i] / HZ[i - 1]); return g[i - 1] + (g[i] - g[i - 1]) * t }
      return g.last().toDouble()
    }
  }
}
