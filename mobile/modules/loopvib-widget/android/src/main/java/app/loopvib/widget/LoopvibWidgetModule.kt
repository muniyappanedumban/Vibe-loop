package app.loopvib.widget

import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class LoopvibWidgetModule : Module() {
  private val context: Context get() = requireNotNull(appContext.reactContext).applicationContext

  override fun definition() = ModuleDefinition {
    Name("LoopvibWidget")
    /** Offer it in the phone's own widget list, or take it away there. Taking it away removes a placed one too. */
    Function("allow") { on: Boolean ->
      val want = if (on) PackageManager.COMPONENT_ENABLED_STATE_ENABLED else PackageManager.COMPONENT_ENABLED_STATE_DEFAULT
      val pm = context.packageManager; val me = LoopvibWidget.self(context)
      if (!on) LoopvibWidget.show(context, null)
      if (pm.getComponentEnabledSetting(me) != want) pm.setComponentEnabledSetting(me, want, PackageManager.DONT_KILL_APP)
    }
    Function("show") { json: String? -> LoopvibWidget.show(context, json) }
    Function("placed") { LoopvibWidget.count(context) }
    Function("canAdd") { Build.VERSION.SDK_INT >= 26 && AppWidgetManager.getInstance(context)?.isRequestPinAppWidgetSupported == true }
    /** The phone asks the person itself; nothing is placed without their yes. */
    Function("add") { Build.VERSION.SDK_INT >= 26 && AppWidgetManager.getInstance(context)?.requestPinAppWidget(LoopvibWidget.self(context), null, null) == true }
  }
}
