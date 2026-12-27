package app.loopvib.mobile

// Orders and calls that ring (server ring.py): a store's new order, a driver's new job, a call to a phone that is away. A push with "ringId" is not shown as a usual notice: its sound repeats until somebody answers ("ringStop")
// or its seconds are over. On a locked phone, and only when the person allowed it, a page fills the screen. It never shows a name, an address or an amount, and opens nothing by itself.
import android.app.Activity
import android.app.Application
import android.app.KeyguardManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.media.AudioAttributes
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.app.NotificationCompat
import com.google.firebase.messaging.RemoteMessage
import expo.modules.notifications.service.ExpoFirebaseMessagingService
import org.json.JSONObject
import java.io.File
import java.lang.ref.WeakReference

object VlRing {
  const val CHANNEL = "orders_ring"; const val CALLS = "calls_ring"
  private val okId = Regex("^[A-Za-z0-9_.-]{1,60}$")
  var page: WeakReference<VlRingActivity>? = null
  private fun manager(c: Context) = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
  private fun tag(id: String) = "ring-$id"      // the app takes the same notice away by this name (expo-notifications: tag, 0)
  fun full(c: Context) = Build.VERSION.SDK_INT < 34 || manager(c).canUseFullScreenIntent()

  /** Is it one of ours? Then it is dealt with here and nowhere else. */
  fun take(c: Context, raw: String?): Boolean {
    val d = try { JSONObject(raw ?: return false) } catch (_: Throwable) { return false }
    val stop = d.optString("ringStop"); if (okId.matches(stop)) { stop(c, stop); return true }
    val id = d.optString("ringId"); if (!okId.matches(id)) return false
    ring(c, id, d.optString("kind"), d.optLong("ringSecs", 30).coerceIn(5, 900) * 1000); return true
  }

  private fun channel(c: Context, id: String) {
    if (Build.VERSION.SDK_INT < 26 || manager(c).getNotificationChannel(id) != null) return
    manager(c).createNotificationChannel(NotificationChannel(id, if (id == CALLS) "Calls that ring" else "Orders that ring", NotificationManager.IMPORTANCE_HIGH).apply {
      setSound(sound(c), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).build()); enableVibration(true); vibrationPattern = longArrayOf(0, 500, 300, 500); lockscreenVisibility = NotificationCompat.VISIBILITY_PUBLIC })
  }
  private fun sound(c: Context): Uri = Uri.parse("${ContentResolver.SCHEME_ANDROID_RESOURCE}://${c.packageName}/raw/ring")

  fun words(kind: String) = when (kind) { "call_invite" -> "Somebody is calling you"; "driver_job" -> "New delivery"; else -> "New order" }      // never who: anybody can read a locked screen
  private fun ring(c: Context, id: String, kind: String, ms: Long) {
    val line = if (kind == "call_invite") CALLS else CHANNEL; channel(c, line); val n = id.hashCode(); val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    val app = c.packageManager.getLaunchIntentForPackage(c.packageName) ?: return
    val page = Intent(c, VlRingActivity::class.java).putExtra("id", id).putExtra("kind", kind).putExtra("until", System.currentTimeMillis() + ms).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION)
    val b = NotificationCompat.Builder(c, line).setSmallIcon(icon(c)).setContentTitle(words(kind)).setContentText("Open LoopVib to answer").setPriority(NotificationCompat.PRIORITY_MAX).setCategory(NotificationCompat.CATEGORY_CALL)
      .setVisibility(NotificationCompat.VISIBILITY_PUBLIC).setSound(sound(c)).setVibrate(longArrayOf(0, 500, 300, 500)).setAutoCancel(true).setTimeoutAfter(ms).setContentIntent(PendingIntent.getActivity(c, n, app, flags))
    if (full(c)) b.setFullScreenIntent(PendingIntent.getActivity(c, n + 1, page, flags), true)
    val out = b.build(); out.flags = out.flags or android.app.Notification.FLAG_INSISTENT      // the sound repeats until it is opened, swiped away, stopped or over
    try { manager(c).notify(tag(id), 0, out) } catch (_: SecurityException) {}      // notifications are off for LoopVib
  }
  private fun icon(c: Context): Int { val i = c.resources.getIdentifier("notification_icon", "drawable", c.packageName); return if (i != 0) i else c.applicationInfo.icon }
  fun stop(c: Context, id: String) { manager(c).cancel(tag(id), 0); Handler(Looper.getMainLooper()).post { page?.get()?.let { if (it.ringId == id) it.finish() } } }

  /** For the app (lib/ringSetup.ts): may a page fill the screen on this phone? Written when the app comes to the front. */
  @JvmStatic fun begin(app: Application) {
    app.registerActivityLifecycleCallbacks(object : Application.ActivityLifecycleCallbacks {
      override fun onActivityResumed(a: Activity) { Thread { try { File(app.filesDir, "vl-ring.json").writeText(JSONObject().put("full", full(app)).toString()) } catch (_: Throwable) {} }.start() }
      override fun onActivityCreated(a: Activity, b: Bundle?) {} override fun onActivityStarted(a: Activity) {} override fun onActivityPaused(a: Activity) {} override fun onActivityStopped(a: Activity) {}
      override fun onActivitySaveInstanceState(a: Activity, b: Bundle) {} override fun onActivityDestroyed(a: Activity) {}
    })
  }
}

class VlMessagingService : ExpoFirebaseMessagingService() {
  override fun onMessageReceived(remoteMessage: RemoteMessage) { if (!VlRing.take(this, remoteMessage.data["body"])) super.onMessageReceived(remoteMessage) }
}

/** Over the locked screen: two words and two buttons. "Open" asks the phone to be unlocked first, then opens LoopVib. */
class VlRingActivity : Activity() {
  var ringId = ""
  private val hand = Handler(Looper.getMainLooper())
  override fun onCreate(b: Bundle?) {
    super.onCreate(b)
    if (Build.VERSION.SDK_INT >= 27) { setShowWhenLocked(true); setTurnScreenOn(true) } else @Suppress("DEPRECATION") window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); show(intent)
  }
  override fun onNewIntent(i: Intent) { super.onNewIntent(i); setIntent(i); show(i) }
  private fun show(i: Intent) {
    ringId = i.getStringExtra("id") ?: ""; val left = i.getLongExtra("until", 0) - System.currentTimeMillis(); if (ringId == "" || left <= 0) { finish(); return }
    VlRing.page = WeakReference(this); hand.removeCallbacksAndMessages(null); hand.postDelayed({ finish() }, left)
    val dark = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES; val ink = Color.parseColor(if (dark) "#F4F6FF" else "#0E1838"); val soft = Color.parseColor(if (dark) "#B5BEDD" else "#4A5578")
    val px = { dp: Int -> (dp * resources.displayMetrics.density).toInt() }
    val words = { s: String, size: Float, c: Int, bold: Boolean -> TextView(this).apply { text = s; textSize = size; setTextColor(c); gravity = Gravity.CENTER; if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD); setPadding(0, px(6), 0, px(6)) } }
    val button = { s: String, fill: Int, c: Int, go: () -> Unit -> Button(this).apply { text = s; isAllCaps = false; textSize = 18f; setTextColor(c); stateListAnimator = null; background = GradientDrawable().apply { cornerRadius = px(28).toFloat(); setColor(fill) }; setOnClickListener { go() } } }
    val wide = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, px(58)).apply { topMargin = px(12) }
    setContentView(LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; setBackgroundColor(Color.parseColor(if (dark) "#0E1838" else "#F5F7FF")); setPadding(px(28), px(48), px(28), px(48))
      addView(android.view.View(context), LinearLayout.LayoutParams(1, 0, 1f)); addView(words("LoopVib", 16f, soft, false)); addView(words(VlRing.words(i.getStringExtra("kind") ?: ""), 34f, ink, true)); addView(words("Unlock your phone to see it", 16f, soft, false)); addView(android.view.View(context), LinearLayout.LayoutParams(1, 0, 1f))
      addView(button("Open", Color.parseColor("#2541B2"), Color.WHITE) { open() }, wide); addView(button("Not now", Color.TRANSPARENT, ink) { VlRing.stop(this@VlRingActivity, ringId); finish() }, wide) })
  }
  private fun open() {
    val go = { VlRing.stop(this, ringId); packageManager.getLaunchIntentForPackage(packageName)?.let { startActivity(it) }; finish() }
    val k = getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager
    if (Build.VERSION.SDK_INT >= 26 && k.isKeyguardLocked) k.requestDismissKeyguard(this, object : KeyguardManager.KeyguardDismissCallback() { override fun onDismissSucceeded() { go() } }) else go()
  }
  override fun onDestroy() { hand.removeCallbacksAndMessages(null); if (VlRing.page?.get() === this) VlRing.page = null; super.onDestroy() }
}

/** The app asks for "full screen": Android's own page for this permission is opened (loopvibring://setup). Nothing else can be reached from here. */
class VlRingSetupActivity : Activity() {
  override fun onCreate(b: Bundle?) {
    super.onCreate(b)
    try { startActivity(if (Build.VERSION.SDK_INT >= 34) Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:$packageName")) else Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)) } catch (_: Throwable) {}
    finish()
  }
}
