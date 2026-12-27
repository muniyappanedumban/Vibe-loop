package app.loopvib.mobile

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import android.view.ViewTreeObserver

/** One start picture (plugins/withCalmStart.js). The window keeps the blue ground and the ring until the app has drawn its own, identical one;
 *  then the plain window comes back, so the picture never shows again behind a keyboard or a page change. */
object VlCalmStart {
  fun begin(activity: Activity) {
    try {
      val decor = activity.window.decorView; val plain = decor.background
      activity.window.setBackgroundDrawableResource(R.drawable.vl_start)
      decor.viewTreeObserver.addOnPreDrawListener(object : ViewTreeObserver.OnPreDrawListener {
        override fun onPreDraw(): Boolean {
          if (drawn(activity.findViewById(android.R.id.content))) {
            decor.viewTreeObserver.removeOnPreDrawListener(this)
            decor.postDelayed({ try { activity.window.setBackgroundDrawable(plain) } catch (_: Throwable) {} }, 1200)
          }
          return true
        }
      })
    } catch (_: Throwable) {}   // a start without the picture is still a start
  }

  /** the app's own view has something in it */
  private fun drawn(v: View?): Boolean {
    if (v !is ViewGroup) return false
    val n = v.javaClass.name
    if ((n.contains("ReactSurfaceView") || n.contains("ReactRootView")) && v.childCount > 0) return true
    for (i in 0 until v.childCount) if (drawn(v.getChildAt(i))) return true
    return false
  }
}
