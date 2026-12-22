package app.loopvib.heat

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Build
import android.os.PowerManager
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

/** How warm the phone is, read from Android itself: the system's heat level (Android 10+) and the battery's temperature. Nothing is stored or sent. */
class LoopvibHeatModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("LoopvibHeat")
    Function("state") {
      val ctx: Context = appContext.reactContext ?: return@Function mapOf("level" to -1, "batteryC" to -1.0)
      val level = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) (ctx.getSystemService(Context.POWER_SERVICE) as? PowerManager)?.currentThermalStatus ?: -1 else -1
      val b: Intent? = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))     // a sticky broadcast: read once, no receiver stays
      val tenths = b?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -10) ?: -10
      mapOf("level" to level, "batteryC" to tenths / 10.0)
    }
  }
}
