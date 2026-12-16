package app.loopvib.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject

/** The home-screen widget (owner, 16 Dec). It only shows what the app last gave it: two numbers, their labels and a time. No name or word from a chat ever comes here. */
class LoopvibWidget : AppWidgetProvider() {
  override fun onUpdate(c: Context, m: AppWidgetManager, ids: IntArray) { ids.forEach { m.updateAppWidget(it, views(c)) } }

  companion object {
    private const val FILE = "loopvib_widget"
    private const val KEY = "shown"
    fun self(c: Context) = ComponentName(c, LoopvibWidget::class.java)
    private fun store(c: Context) = c.getSharedPreferences(FILE, Context.MODE_PRIVATE)
    fun count(c: Context): Int = AppWidgetManager.getInstance(c)?.getAppWidgetIds(self(c))?.size ?: 0

    /** null: signed out or nothing to show. Saved first, then drawn. */
    fun show(c: Context, json: String?) {
      store(c).edit().apply { if (json == null) remove(KEY) else putString(KEY, json) }.apply()
      val m = AppWidgetManager.getInstance(c) ?: return
      val ids = m.getAppWidgetIds(self(c)); if (ids.isNotEmpty()) m.updateAppWidget(ids, views(c))
    }

    private fun tap(c: Context, to: String?): PendingIntent {
      val i = if (to == null) c.packageManager.getLaunchIntentForPackage(c.packageName) ?: Intent()
        else Intent(Intent.ACTION_VIEW, Uri.parse("loopvib://open/FromWidget?to=$to")).setPackage(c.packageName).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      return PendingIntent.getActivity(c, (to ?: "app").hashCode(), i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    }

    internal fun views(c: Context): RemoteViews {
      val v = RemoteViews(c.packageName, R.layout.loopvib_widget); v.setOnClickPendingIntent(R.id.lv_root, tap(c, null))
      val d = try { store(c).getString(KEY, null)?.let { JSONObject(it) } } catch (_: Exception) { null }
      val numbers = d != null && d.has("alerts")
      v.setViewVisibility(R.id.lv_tiles, if (numbers) View.VISIBLE else View.INVISIBLE)
      v.setTextViewText(R.id.lv_when, if (numbers) d!!.optString("when") else "")
      if (numbers) {
        v.setViewVisibility(R.id.lv_talks, if (d!!.has("talks")) View.VISIBLE else View.GONE)      // no chats in this app: alerts only
        v.setTextViewText(R.id.lv_talks_n, d.optString("talks")); v.setTextViewText(R.id.lv_talks_t, d.optString("talksLabel"))
        v.setTextViewText(R.id.lv_alerts_n, d.optString("alerts")); v.setTextViewText(R.id.lv_alerts_t, d.optString("alertsLabel"))
        v.setOnClickPendingIntent(R.id.lv_talks, tap(c, "talks")); v.setOnClickPendingIntent(R.id.lv_alerts, tap(c, "alerts"))
      }
      if (d == null) { v.setTextViewText(R.id.lv_go, c.getString(R.string.loopvib_widget_open)); v.setOnClickPendingIntent(R.id.lv_go, tap(c, null)) }
      else { v.setTextViewText(R.id.lv_go, d.optString("postLabel")); v.setOnClickPendingIntent(R.id.lv_go, tap(c, "post")) }
      return v
    }
  }
}
