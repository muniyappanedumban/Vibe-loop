package app.loopvib.wall

import android.graphics.*
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.service.wallpaper.WallpaperService
import android.view.SurfaceHolder
import org.json.JSONObject
import java.io.File
import kotlin.math.*
import kotlin.random.Random

/** The sky of the hour, or a person's own photo with the light of the hour. It works only while the home or lock screen is seen; between two moves the phone sleeps. No internet, no place: the sun is reckoned for the middle of the state. */
class SkyWall : WallpaperService() {
  override fun onCreateEngine(): Engine = Sky()

  inner class Sky : Engine() {
    private val hand = Handler(Looper.getMainLooper()); private val beat = Runnable { draw() }
    private var seen = false; private var ready = false; private var w = 0; private var h = 0; private var side = 0.5f; private var stamp = -1L; private var rules: JSONObject? = null; private var frames = emptyList<WallRules.Frame>()
    private val held = LinkedHashMap<String, Bitmap>(); private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG); private val veil = Paint(); private val dots = List(22) { floatArrayOf(Random.nextFloat(), Random.nextFloat(), Random.nextFloat()) }

    override fun onCreate(holder: SurfaceHolder) { super.onCreate(holder); setTouchEventsEnabled(false); setOffsetNotificationsEnabled(true) }
    override fun onVisibilityChanged(visible: Boolean) { seen = visible; if (visible) draw() else hand.removeCallbacks(beat) }
    override fun onSurfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) { super.onSurfaceChanged(holder, format, width, height); if (w != width || h != height) held.clear(); w = width; h = height; ready = true; draw() }
    override fun onSurfaceDestroyed(holder: SurfaceHolder) { ready = false; seen = false; hand.removeCallbacks(beat); super.onSurfaceDestroyed(holder) }
    override fun onDestroy() { hand.removeCallbacks(beat); held.clear(); super.onDestroy() }
    override fun onOffsetsChanged(x: Float, y: Float, xs: Float, ys: Float, xp: Int, yp: Int) { val n = x.coerceIn(0f, 1f); if (abs(n - side) > 0.002f) { side = n; if (seen) draw() } }

    private fun load() {
      val f = WallStore.rules(this@SkyWall); val at = f.lastModified(); if (at == stamp && rules != null) return; stamp = at; held.clear(); val r = WallStore.read(this@SkyWall); rules = r
      val a = r?.optJSONArray("frames"); frames = if (a == null) emptyList() else (0 until a.length()).mapNotNull { i -> a.optJSONObject(i)?.let { o -> WallRules.Frame(o.optDouble("up", 0.0), o.optString("way"), o.optString("file")) } }.filter { WallRules.nameOk(it.file) }
    }
    /** At most the two pictures that are needed now, never larger than the screen asks for. */
    private fun picture(name: String): Bitmap? {
      held[name]?.let { return it }; val path = File(WallStore.dir(this@SkyWall), name).path; val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }; BitmapFactory.decodeFile(path, o); if (o.outWidth <= 0 || o.outHeight <= 0) return null
      var k = 1; while (o.outWidth / (k * 2) >= w && o.outHeight / (k * 2) >= h) k *= 2; while (held.size >= 2) held.remove(held.keys.first())
      return try { BitmapFactory.decodeFile(path, BitmapFactory.Options().apply { inSampleSize = k })?.also { held[name] = it } } catch (e: OutOfMemoryError) { held.clear(); null }
    }
    /** Fills the screen and a little more, so that it can glide with the home pages. */
    private fun place(c: Canvas, b: Bitmap, alpha: Float) {
      val k = max(w * 1.08f / b.width, h.toFloat() / b.height); val bw = b.width * k; val bh = b.height * k; val x = -(bw - w) * 0.5f - (side - 0.5f) * min(bw - w, w * 0.16f); val y = h - bh; paint.alpha = (alpha * 255).roundToInt(); c.drawBitmap(b, null, RectF(x, y, x + bw, y + bh), paint)
    }
    private fun draw() {
      hand.removeCallbacks(beat); if (!ready || w <= 0) return; load(); val r = rules; val fps = r?.optInt("fps", 0)?.coerceIn(0, 30) ?: 0; val still = fps == 0 || r?.optBoolean("still") == true || WallStore.rest(this@SkyWall)
      val s = WallRules.sun(System.currentTimeMillis(), r?.optDouble("lat", 22.0) ?: 22.0, r?.optDouble("lng", 79.0) ?: 79.0); val holder = surfaceHolder; var c: Canvas? = null
      try {
        c = holder.lockCanvas(); if (c != null) {
          c.drawColor(Color.rgb(20, 30, 84)); val photo = r?.optString("photo").orEmpty()
          if (WallRules.nameOk(photo)) { picture(photo)?.let { place(c, it, 1f) }; val t = WallRules.tint(s.up); veil.shader = LinearGradient(0f, 0f, 0f, h.toFloat(), t[0], t[1], Shader.TileMode.CLAMP); c.drawRect(0f, 0f, w.toFloat(), h.toFloat(), veil) }
          else WallRules.mix(s, frames)?.let { m -> picture(m.a.file)?.let { place(c, it, 1f) }; if (m.b !== m.a && m.t > 0.01f) picture(m.b.file)?.let { place(c, it, m.t) } }
          if (!still) lights(c, s.up)
        }
      } catch (e: Exception) { /* the surface went away under the drawing */ } finally { if (c != null) try { holder.unlockCanvasAndPost(c) } catch (e: Exception) { } }
      if (seen) hand.postDelayed(beat, if (still) 60_000L else 1000L / fps)
    }
    /** At night small stars that breathe, by day bits of light that rise slowly. */
    private fun lights(c: Canvas, up: Double) {
      val t = SystemClock.elapsedRealtime() / 1000f; val night = up < -4; val unit = min(w, h) / 360f; paint.color = Color.WHITE
      for (d in dots) { val swing = (sin(t * (0.5f + d[2]) + d[0] * 20f) + 1) / 2; val x: Float; val y: Float
        if (night) { x = d[0] * w; y = d[1] * h * 0.55f } else { x = (d[0] + sin(t * 0.07f + d[2] * 9f) * 0.03f) * w; y = ((d[1] - t * (0.004f + d[2] * 0.006f)) % 1f + 1f) % 1f * h }
        paint.alpha = ((if (night) 60 + 160 * swing else 14 + 46 * swing)).roundToInt(); c.drawCircle(x, y, unit * (if (night) 0.7f + d[2] else 1.2f + 2.2f * d[2]), paint) }
      paint.alpha = 255
    }
  }
}
