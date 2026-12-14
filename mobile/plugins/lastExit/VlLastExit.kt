package app.loopvib.mobile

// Why did the app close last time? Android keeps the answer (a crash, out of memory, not responding); a crash outside
// JavaScript never reaches lib/crash.ts by itself. At every start this writes one small file that lib/lastExit.ts reads,
// sends once to the crash list and deletes. Only the reason, sizes and code names are kept: never text from the screen.
import android.app.ActivityManager
import android.app.Application
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build
import org.json.JSONObject
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean

object VlLastExit {
  private val begun = AtomicBoolean(false)
  private fun out(app: Context) = File(app.filesDir, "vl-last-exit.json")
  private fun crashFile(app: Context) = File(app.filesDir, "vl-last-java.txt")

  @JvmStatic
  fun begin(app: Application) {
    if (!begun.compareAndSet(false, true)) return
    try { keepJava(app) } catch (_: Throwable) {}
    Thread { try { save(app) } catch (_: Throwable) {} }.start()
  }

  /** A crash in Kotlin or Java code: the class names and code lines only (a message could hold a person's words). */
  private fun keepJava(app: Context) {
    val before = Thread.getDefaultUncaughtExceptionHandler()
    Thread.setDefaultUncaughtExceptionHandler { t, e ->
      try {
        val sb = StringBuilder(); var x: Throwable? = e; var depth = 0
        while (x != null && depth++ < 4) { sb.append(x.javaClass.name).append('\n'); x.stackTrace.take(25).forEach { sb.append("  at ").append(it).append('\n') }; x = x.cause }
        crashFile(app).writeText(sb.toString().take(8000))
      } catch (_: Throwable) {}
      before?.uncaughtException(t, e)
    }
  }

  private fun save(app: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) { val j = crashFile(app); if (j.exists()) { write(app, JSONObject().put("at", j.lastModified()).put("reason", 4).put("importance", 100).put("trace", j.readText())); j.delete() }; return }
    val am = app.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
    val last = am.getHistoricalProcessExitReasons(null, 0, 5).firstOrNull { it.processName == app.packageName } ?: return
    val prefs = app.getSharedPreferences("vl-last-exit", Context.MODE_PRIVATE)
    if (prefs.getLong("at", 0) == last.timestamp) return
    prefs.edit().putLong("at", last.timestamp).apply()
    val j = crashFile(app); val trace = when (last.reason) {
      ApplicationExitInfo.REASON_CRASH -> if (j.exists()) j.readText() else ""
      ApplicationExitInfo.REASON_CRASH_NATIVE -> names(last)
      ApplicationExitInfo.REASON_ANR -> mainThread(last)
      else -> ""
    }
    j.delete()
    write(app, JSONObject().put("at", last.timestamp).put("reason", last.reason).put("status", last.status)
      .put("importance", last.importance).put("pssMb", last.pss / 1024).put("rssMb", last.rss / 1024).put("trace", trace))
  }

  private fun write(app: Context, o: JSONObject) { out(app).writeText(o.toString()) }

  /** The system's report of a native crash is binary and also holds memory: only library and function names are taken. */
  private fun names(x: ApplicationExitInfo): String {
    val b = x.traceInputStream?.use { it.readNBytesUpTo(2_000_000) } ?: return ""
    val sb = StringBuilder(); val cur = StringBuilder(); val seen = LinkedHashSet<String>()
    fun end() { val s = cur.toString(); cur.setLength(0); if (s.length in 5..200 && CODE.containsMatchIn(s) && !s.contains(' ')) seen.add(s) }
    for (c in b) { val i = c.toInt(); if (i in 32..126) cur.append(i.toChar()) else end(); if (seen.size >= 80) break }
    end(); seen.forEach { sb.append(it).append('\n') }
    return sb.toString().take(6000)
  }
  private val CODE = Regex("""\.so$|^_Z|::|^SIG[A-Z]+$|^SEGV_|^art_""")

  private fun mainThread(x: ApplicationExitInfo): String {
    val t = x.traceInputStream?.use { String(it.readNBytesUpTo(400_000)) } ?: return ""
    val at = t.indexOf("\"main\""); return if (at < 0) "" else t.substring(at).lineSequence().takeWhile { it.isNotBlank() }.filter { it.trimStart().startsWith("at ") || it.trimStart().startsWith("native:") }.take(40).joinToString("\n")
  }

  private fun java.io.InputStream.readNBytesUpTo(max: Int): ByteArray {
    val o = java.io.ByteArrayOutputStream(); val buf = ByteArray(16_384)
    while (o.size() < max) { val n = read(buf); if (n < 0) break; o.write(buf, 0, n) }
    return o.toByteArray()
  }
}
