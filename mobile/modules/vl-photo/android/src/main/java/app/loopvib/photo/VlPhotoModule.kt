package app.loopvib.photo

// Makes a picked photo ready to send without ever holding the full picture in memory. expo-image-picker decodes all of it first:
// a 200 MP phone photo (16320 x 12240) is about 800 MB as a bitmap, so the app hung or was closed by Android. Here the decoder itself
// reads a smaller picture. The place and camera details in the file are not copied over.
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.media.ExifInterface
import android.os.Build
import expo.modules.kotlin.exception.CodedException
import expo.modules.kotlin.functions.Queues
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import java.io.File
import kotlin.math.max
import kotlin.math.roundToInt

class PhotoException(cause: Throwable) : CodedException("ERR_VL_PHOTO", "This photo could not be opened", cause)

class VlPhotoModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("VlPhoto")

    AsyncFunction("shrink") { path: String, maxSide: Int, quality: Double ->
      try {
        shrink(File(path), maxSide, (quality * 100).roundToInt().coerceIn(1, 100))
      } catch (e: Throwable) {       // an OutOfMemoryError too: said in words, the app stays open
        throw PhotoException(e)
      }
    }

    // The picture in the phone's recent-apps list. Our own picker covers only half the screen and no event reaches us when the person presses
    // Home from inside it, so Android is told beforehand not to keep a picture of Hush. False when this phone (before Android 13) can't do it.
    AsyncFunction("hideInRecents") { hide: Boolean ->
      val a = appContext.currentActivity
      if (Build.VERSION.SDK_INT < 33 || a == null) return@AsyncFunction false
      a.setRecentsScreenshotEnabled(!hide)
      return@AsyncFunction hide
    }.runOnQueue(Queues.MAIN)
  }

  private fun shrink(src: File, maxSide: Int, quality: Int): Map<String, Any> {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeFile(src.path, bounds)
    val png = bounds.outMimeType == "image/png"
    val bitmap = if (Build.VERSION.SDK_INT >= 28) decode(src, maxSide) else decodeOld(src, maxSide, bounds)
    try {
      val out = File(src.parentFile, "vl-${System.nanoTime()}.${if (png) "png" else "jpg"}")
      out.outputStream().use { bitmap.compress(if (png) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, quality, it) }
      return mapOf("path" to out.path, "width" to bitmap.width, "height" to bitmap.height, "size" to out.length().toDouble(), "mime" to if (png) "image/png" else "image/jpeg")
    } finally {
      bitmap.recycle()
    }
  }

  @androidx.annotation.RequiresApi(28)
  private fun decode(src: File, maxSide: Int): Bitmap = ImageDecoder.decodeBitmap(ImageDecoder.createSource(src)) { d, info, _ ->
    d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
    val long = max(info.size.width, info.size.height)
    if (long > maxSide) {
      val k = maxSide.toDouble() / long
      d.setTargetSize(max(1, (info.size.width * k).roundToInt()), max(1, (info.size.height * k).roundToInt()))
    }
  }

  private fun decodeOld(src: File, maxSide: Int, b: BitmapFactory.Options): Bitmap {
    var step = 1
    while (max(b.outWidth, b.outHeight) / step > maxSide) step *= 2
    val raw = BitmapFactory.decodeFile(src.path, BitmapFactory.Options().apply { inSampleSize = step }) ?: throw IllegalStateException("not a photo")
    val turn = when (ExifInterface(src.path).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1)) { 3 -> 180f; 6 -> 90f; 8 -> 270f; else -> 0f }
    if (turn == 0f) return raw
    val turned = Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, Matrix().apply { postRotate(turn) }, true)
    if (turned !== raw) raw.recycle()
    return turned
  }
}
