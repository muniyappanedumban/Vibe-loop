package app.loopvib.video

// M09: a picked video made smaller before it is sent (lib/smallVideo.ts). H.264 MP4, short side at most maxSide * 9 / 16.
// Used only while features.videoShrink is ON; any failure rejects and the app sends the video as picked.
import android.net.Uri
import android.os.Handler
import android.os.Looper
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.effect.Presentation
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import expo.modules.kotlin.Promise
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import java.io.File

class VlVideoModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("VlVideo")

    AsyncFunction("shrink") { path: String, maxSide: Int, promise: Promise ->
      val ctx = appContext.reactContext ?: run { promise.reject("E_NO_CONTEXT", "no context", null); return@AsyncFunction }
      val src = File(path)
      if (!src.exists()) { promise.reject("E_NO_FILE", "file not found", null); return@AsyncFunction }
      val out = File(ctx.cacheDir, "small-${System.currentTimeMillis()}.mp4")
      val short = (maxSide * 9 / 16).coerceAtLeast(240)
      Handler(Looper.getMainLooper()).post {     // media3 wants a Looper thread
        try {
          val item = EditedMediaItem.Builder(MediaItem.fromUri(Uri.fromFile(src)))
            .setEffects(Effects(listOf(), listOf(Presentation.createForWidthAndHeight(maxSide, maxSide, Presentation.LAYOUT_SCALE_TO_FIT))))
            .build()
          val t = Transformer.Builder(ctx)
            .setVideoMimeType(MimeTypes.VIDEO_H264)
            .addListener(object : Transformer.Listener {
              override fun onCompleted(composition: Composition, result: ExportResult) {
                promise.resolve(mapOf("path" to out.absolutePath, "width" to result.width, "height" to result.height, "size" to out.length().toDouble()))
              }
              override fun onError(composition: Composition, result: ExportResult, e: ExportException) {
                out.delete(); promise.reject("E_SHRINK", e.message ?: "shrink failed", e)
              }
            })
            .build()
          t.start(item, out.absolutePath)
        } catch (e: Throwable) {
          out.delete(); promise.reject("E_SHRINK", e.message ?: "shrink failed", e)
        }
      }
    }
  }
}
