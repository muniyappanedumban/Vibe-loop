package app.vibeloop.mobile

// 1:1 call background blur (features.callBackground1to1, OFF; owner OK 13 Dec). Registered as "vlBlur" with
// react-native-webrtc; the app turns it on with track._setVideoEffects(["vlBlur"]). The person is found by Google
// ML Kit selfie segmentation on the phone; the frame never leaves it. Segmentation runs on every 3rd frame and the
// mask is reused between, to keep the phone cool.
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.segmentation.Segmentation
import com.google.mlkit.vision.segmentation.SegmentationMask
import com.google.mlkit.vision.segmentation.selfie.SelfieSegmenterOptions
import com.oney.WebRTCModule.videoEffects.VideoFrameProcessor
import com.oney.WebRTCModule.videoEffects.VideoFrameProcessorFactoryInterface
import org.webrtc.JavaI420Buffer
import org.webrtc.SurfaceTextureHelper
import org.webrtc.VideoFrame
import org.webrtc.YuvHelper
import java.nio.ByteBuffer
import java.util.concurrent.TimeUnit

class VlBlurFactory : VideoFrameProcessorFactoryInterface {
  override fun build(): VideoFrameProcessor = VlBlurProcessor()
}

class VlBlurProcessor : VideoFrameProcessor {
  private val segmenter = Segmentation.getClient(SelfieSegmenterOptions.Builder().setDetectorMode(SelfieSegmenterOptions.STREAM_MODE).build())
  private var n = 0
  private var mask: Bitmap? = null
  private val clear = Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN) }

  override fun process(frame: VideoFrame, textureHelper: SurfaceTextureHelper?): VideoFrame {
    return try { blur(frame) } catch (e: Throwable) { frame.retain(); frame }   // any trouble: send the camera as it is
  }

  private fun blur(frame: VideoFrame): VideoFrame {
    val i420 = frame.buffer.toI420() ?: run { frame.retain(); return frame }
    val w = i420.width; val h = i420.height
    val argb = toBitmap(i420); i420.release()
    if (n++ % 3 == 0 || mask == null) mask = personMask(argb, frame.rotation)
    val m = mask ?: run { frame.retain(); return frame }
    // background: shrink and grow back (a cheap strong blur); person: the sharp frame cut out by the mask
    val small = Bitmap.createScaledBitmap(argb, maxOf(1, w / 16), maxOf(1, h / 16), true)
    val out = Bitmap.createScaledBitmap(small, w, h, true).copy(Bitmap.Config.ARGB_8888, true); small.recycle()
    val person = argb.copy(Bitmap.Config.ARGB_8888, true); argb.recycle()
    Canvas(person).drawBitmap(Bitmap.createScaledBitmap(m, w, h, true), 0f, 0f, clear)
    Canvas(out).drawBitmap(person, 0f, 0f, null); person.recycle()
    val buf = fromBitmap(out); out.recycle()
    return VideoFrame(buf, frame.rotation, frame.timestampNs)
  }

  private fun personMask(b: Bitmap, rotation: Int): Bitmap? {
    // the camera frame lies on its side on most phones: stand it up for the segmenter, then turn the mask back
    val up = if (rotation % 360 == 0) b else Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { postRotate(rotation.toFloat()) }, false)
    val r: SegmentationMask = Tasks.await(segmenter.process(InputImage.fromBitmap(up, 0)), 200, TimeUnit.MILLISECONDS)
    if (up !== b) up.recycle()
    val mw = r.width; val mh = r.height; val fb = r.buffer; fb.rewind()
    val px = IntArray(mw * mh) { val c = fb.float; Color.argb((c * 255).toInt().coerceIn(0, 255), 0, 0, 0) }
    val m = Bitmap.createBitmap(px, mw, mh, Bitmap.Config.ARGB_8888)
    return if (rotation % 360 == 0) m else Bitmap.createBitmap(m, 0, 0, mw, mh, Matrix().apply { postRotate(-rotation.toFloat()) }, false).also { m.recycle() }
  }

  private fun toBitmap(b: VideoFrame.I420Buffer): Bitmap {
    val w = b.width; val h = b.height; val px = IntArray(w * h)
    val y = b.dataY; val u = b.dataU; val v = b.dataV
    for (j in 0 until h) for (i in 0 until w) {
      val yy = (y.get(j * b.strideY + i).toInt() and 0xff) - 16
      val uu = (u.get((j / 2) * b.strideU + i / 2).toInt() and 0xff) - 128
      val vv = (v.get((j / 2) * b.strideV + i / 2).toInt() and 0xff) - 128
      val c = 1.164f * yy
      px[j * w + i] = Color.rgb((c + 1.596f * vv).toInt().coerceIn(0, 255), (c - 0.392f * uu - 0.813f * vv).toInt().coerceIn(0, 255), (c + 2.017f * uu).toInt().coerceIn(0, 255))
    }
    return Bitmap.createBitmap(px, w, h, Bitmap.Config.ARGB_8888)
  }

  private fun fromBitmap(b: Bitmap): VideoFrame.Buffer {
    val w = b.width; val h = b.height; val px = IntArray(w * h); b.getPixels(px, 0, w, 0, 0, w, h)
    val abgr = ByteBuffer.allocateDirect(w * h * 4)
    for (p in px) { abgr.put(Color.red(p).toByte()); abgr.put(Color.green(p).toByte()); abgr.put(Color.blue(p).toByte()); abgr.put(0xff.toByte()) }
    abgr.rewind()
    val out = JavaI420Buffer.allocate(w, h)
    YuvHelper.ABGRToI420(abgr, w * 4, out.dataY, out.strideY, out.dataU, out.strideU, out.dataV, out.strideV, w, h)
    return out
  }
}
