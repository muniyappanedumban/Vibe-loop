package app.loopvib.wall

import android.app.WallpaperManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

/** The door between the app and the two wallpapers. Android itself shows the preview and asks the person; nothing is set without their yes. */
class LoopvibWallModule : Module() {
  private val context: Context get() = requireNotNull(appContext.reactContext).applicationContext

  override fun definition() = ModuleDefinition {
    Name("LoopvibWall")
    Function("can") { WallpaperManager.getInstance(context)?.isWallpaperSupported == true && context.packageManager.hasSystemFeature(PackageManager.FEATURE_LIVE_WALLPAPER) }
    /** Which of ours is behind the home screen now: "sky", "film" or nothing. */
    Function("now") { val at = try { WallpaperManager.getInstance(context)?.wallpaperInfo?.component } catch (e: Exception) { null }; when (at) { WallStore.sky(context) -> "sky"; WallStore.film(context) -> "film"; else -> "" } }
    /** A copy of a picture or film in the app's own folder. False: larger than allowed, or it can't be read. */
    AsyncFunction("put") { uri: String, name: String, mostBytes: Double -> try { WallStore.open(context, uri)?.use { WallStore.put(context, name, it, mostBytes.toLong()) } ?: false } catch (e: java.io.IOException) { false } catch (e: SecurityException) { false } }
    Function("rules") { json: String -> WallStore.write(context, json) }
    /** Opens the phone's own preview with its "set" button. */
    Function("open") { film: Boolean ->
      val me = if (film) WallStore.film(context) else WallStore.sky(context); val pm = context.packageManager
      if (pm.getComponentEnabledSetting(me) != PackageManager.COMPONENT_ENABLED_STATE_ENABLED) pm.setComponentEnabledSetting(me, PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP)
      val a = appContext.currentActivity
      try { val i = WallStore.chooser(context, film); if (a != null) a.startActivity(i.setFlags(0)) else context.startActivity(i); true }
      catch (e: Exception) { try { context.startActivity(Intent(WallpaperManager.ACTION_LIVE_WALLPAPER_CHOOSER).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); true } catch (e2: Exception) { false } }
    }
  }
}
