package app.loopvib.wall

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.BatteryManager
import android.os.PowerManager
import android.provider.Settings
import org.json.JSONObject
import java.io.File
import java.io.InputStream

/** The files of the wallpaper in the app's own folder: pictures or a film, and a small text that says what to do with them. */
object WallStore {
  fun dir(c: Context) = File(c.filesDir, "loopvib-wall").apply { mkdirs() }
  fun rules(c: Context) = File(dir(c), "wall.json")
  fun sky(c: Context) = ComponentName(c.packageName, "app.loopvib.wall.SkyWall")
  fun film(c: Context) = ComponentName(c.packageName, "app.loopvib.wall.FilmWall")
  /** Written beside the old one and then put in its place, so the wallpaper never reads half a file. False: larger than allowed. */
  fun put(c: Context, name: String, from: InputStream, most: Long): Boolean {
    require(WallRules.nameOk(name)); val part = File(dir(c), "$name.part"); var n = 0L
    try {
      part.outputStream().use { out -> val b = ByteArray(65536); while (true) { val k = from.read(b); if (k < 0) break; n += k; if (n > most) return false; out.write(b, 0, k) } }
      return n > 0 && part.renameTo(File(dir(c), name))
    } finally { part.delete() }
  }
  fun open(c: Context, uri: String): InputStream? = Uri.parse(uri).let { u -> if (u.scheme == "file") u.path?.let { File(it).inputStream() } else c.contentResolver.openInputStream(u) }
  fun write(c: Context, json: String) { val o = JSONObject(json).toString().byteInputStream(); val part = File(dir(c), "wall.json.part"); part.outputStream().use { o.copyTo(it) }; part.renameTo(rules(c)) }
  fun read(c: Context): JSONObject? = try { JSONObject(rules(c).readText()) } catch (e: Exception) { null }
  /** Battery low, battery saver on, or animations off in the phone's settings: then nothing moves. */
  fun rest(c: Context): Boolean {
    if ((c.getSystemService(Context.POWER_SERVICE) as? PowerManager)?.isPowerSaveMode == true || Settings.Global.getFloat(c.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f) return true
    val b = c.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager ?: return false; return !b.isCharging && b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) in 1..19
  }
  fun chooser(c: Context, film: Boolean): Intent = Intent(android.app.WallpaperManager.ACTION_CHANGE_LIVE_WALLPAPER).putExtra(android.app.WallpaperManager.EXTRA_LIVE_WALLPAPER_COMPONENT, if (film) film(c) else sky(c)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
}
