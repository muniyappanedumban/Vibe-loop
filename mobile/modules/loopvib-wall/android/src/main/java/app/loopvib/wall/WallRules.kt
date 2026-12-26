package app.loopvib.wall

import kotlin.math.*

/** Where the sun stands, which two pictures of the day belong to it, and how a photo is tinted. Sums only, the same as in the app (src/engines/astro.ts). */
object WallRules {
  private const val RAD = PI / 180
  class Sun(val up: Double, val rising: Boolean)
  class Frame(val up: Double, val way: String, val file: String)      // way: "r" morning, "f" evening, "b" both
  class Mix(val a: Frame, val b: Frame, val t: Float)

  fun sun(ms: Long, lat: Double, lng: Double): Sun {
    val d = (ms - 946728000000L) / 86400000.0; val g = (357.529 + 0.98560028 * d) * RAD; val l = (280.459 + 0.98564736 * d + 1.915 * sin(g) + 0.02 * sin(2 * g)) * RAD; val e = (23.439 - 0.00000036 * d) * RAD
    val ra = atan2(cos(e) * sin(l), cos(l)); val de = asin(sin(e) * sin(l)); val h = (280.46061837 + 360.98564736629 * d + lng) * RAD - ra
    return Sun(asin(sin(lat * RAD) * sin(de) + cos(lat * RAD) * cos(de) * cos(h)) / RAD, sin(h) < 0)
  }
  /** The picture below and the picture above the sun's height on this half of the day, and how far it is between them. */
  fun mix(s: Sun, all: List<Frame>): Mix? {
    val half = all.filter { it.way == "b" || it.way == (if (s.rising) "r" else "f") }.sortedBy { it.up }; if (half.isEmpty()) return null
    val i = half.indexOfLast { it.up <= s.up }; if (i < 0) return Mix(half.first(), half.first(), 0f); if (i == half.size - 1) return Mix(half[i], half[i], 0f)
    val a = half[i]; val b = half[i + 1]; return Mix(a, b, if (b.up - a.up < 0.01) 0f else ((s.up - a.up) / (b.up - a.up)).toFloat().coerceIn(0f, 1f))
  }
  /** A colour laid over a person's photo, above and below: none by day, warm with a low sun, deep blue at night. */
  fun tint(up: Double): IntArray {
    val night = ((-up - 1) / 11).coerceIn(0.0, 1.0); val warm = (1 - abs(up - 1) / 9).coerceIn(0.0, 1.0)
    return if (night * 0.55 >= warm * 0.3) intArrayOf(argb(night * 0.58, 6, 12, 40), argb(night * 0.42, 12, 16, 52)) else intArrayOf(argb(warm * 0.16, 90, 50, 110), argb(warm * 0.34, 236, 130, 60))
  }
  private fun argb(a: Double, r: Int, g: Int, b: Int) = ((a * 255).roundToInt() shl 24) or (r shl 16) or (g shl 8) or b
  private val NAME = Regex("[a-z0-9]{1,16}\\.(png|jpg|mp4)")
  fun nameOk(n: String) = NAME.matches(n)
}
