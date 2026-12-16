package app.loopvib.widget

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.widget.FrameLayout
import android.widget.TextView
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class WidgetTest {
  private val c: Context = InstrumentationRegistry.getInstrumentation().targetContext
  private val full = """{"talks":"3","talksLabel":"Messages","alerts":"12","alertsLabel":"Alerts","when":"16 Dec, 8:24 am","postLabel":"New post"}"""

  private fun draw(json: String?, name: String, night: Boolean = false, high: Int = 150, wide: Int = 260): View {
    LoopvibWidget.show(c, json); var out: View? = null
    val look = c.createConfigurationContext(Configuration(c.resources.configuration).apply { uiMode = (uiMode and Configuration.UI_MODE_NIGHT_MASK.inv()) or if (night) Configuration.UI_MODE_NIGHT_YES else Configuration.UI_MODE_NIGHT_NO })
    InstrumentationRegistry.getInstrumentation().runOnMainSync {
      val px = look.resources.displayMetrics.density; val w = (wide * px).toInt(); val h = (high * px).toInt()
      val v = LoopvibWidget.views(c).apply(look, FrameLayout(look))
      v.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY)); v.layout(0, 0, w, h)
      val b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888); v.draw(Canvas(b))
      File(c.getExternalFilesDir(null), "$name.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }; out = v
    }
    return out!!
  }
  private fun text(v: View, id: Int) = v.findViewById<TextView>(id).text.toString()

  @Test fun numbersAndOneButton() {
    val v = draw(full, "light"); draw(full, "dark", true)
    val small = draw(full.replace("\"3\"", "\"99+\"").replace("\"12\"", "\"99+\""), "small", false, 110, 230)      // the smallest it can be: no word is cut off
    for (id in listOf(R.id.lv_talks_n, R.id.lv_talks_t, R.id.lv_alerts_n, R.id.lv_alerts_t, R.id.lv_go)) { val t = small.findViewById<TextView>(id)
      assertTrue("cut: ${t.text}", t.height >= t.layout.height && t.layout.getEllipsisCount(0) == 0 && t.bottom <= (t.parent as View).height && t.right <= (t.parent as View).width) }
    assertEquals("3", text(v, R.id.lv_talks_n)); assertEquals("12", text(v, R.id.lv_alerts_n)); assertEquals("New post", text(v, R.id.lv_go))
  }
  @Test fun appLockShowsNoNumbers() { val v = draw("""{"postLabel":"New post"}""", "locked"); assertEquals(View.INVISIBLE, v.findViewById<View>(R.id.lv_tiles).visibility); assertEquals("", text(v, R.id.lv_when)) }
  @Test fun signedOutForgetsEverything() {
    draw(full, "before"); val v = draw(null, "signedout")
    assertEquals("", text(v, R.id.lv_talks_n)); assertEquals("Open LoopVib", text(v, R.id.lv_go)); assertTrue(c.getSharedPreferences("loopvib_widget", 0).all.isEmpty())
  }
  @Test fun brokenWordsDoNotCrash() { assertEquals("Open LoopVib", text(draw("{oops", "broken"), R.id.lv_go)) }
  @Test fun offMeansNotInThePhonesList() {
    val pm = c.packageManager; val me = ComponentName(c, LoopvibWidget::class.java); fun listed() = AppWidgetManager.getInstance(c).installedProviders.any { it.provider == me }
    assertFalse(listed())
    pm.setComponentEnabledSetting(me, PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP); Thread.sleep(3000); assertTrue(listed())
    pm.setComponentEnabledSetting(me, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT, PackageManager.DONT_KILL_APP); Thread.sleep(3000); assertFalse(listed())
  }
}
