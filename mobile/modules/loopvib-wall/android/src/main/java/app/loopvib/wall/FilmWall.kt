package app.loopvib.wall

import android.media.MediaPlayer
import android.service.wallpaper.WallpaperService
import android.view.SurfaceHolder
import java.io.File

/** A person's own short film behind the home screen, without sound, round and round. It stands still when nobody looks, with a low battery, and in the battery saver. A service of its own: a surface that showed a film cannot be drawn on. */
class FilmWall : WallpaperService() {
  override fun onCreateEngine(): Engine = Film()

  inner class Film : Engine() {
    private var play: MediaPlayer? = null; private var set = false; private var seen = false; private var stamp = -1L
    private fun file() = File(WallStore.dir(this@FilmWall), "film.mp4")
    override fun onSurfaceCreated(holder: SurfaceHolder) { super.onSurfaceCreated(holder); begin(holder) }
    private fun begin(holder: SurfaceHolder) {
      end(); val f = file(); stamp = f.lastModified(); if (!f.exists()) return
      try { play = MediaPlayer().apply { setDataSource(f.path); setSurface(holder.surface); isLooping = true; setVolume(0f, 0f); setOnErrorListener { _, _, _ -> end(); true }
        setOnPreparedListener { set = true; try { it.setVideoScalingMode(MediaPlayer.VIDEO_SCALING_MODE_SCALE_TO_FIT_WITH_CROPPING) } catch (e: Exception) { }; it.seekTo(0); go() }; prepareAsync() } } catch (e: Exception) { end() }
    }
    private fun go() { val p = play ?: return; if (!set) return; try { if (seen && !WallStore.rest(this@FilmWall)) p.start() else if (p.isPlaying) p.pause() } catch (e: IllegalStateException) { end() } }
    private fun end() { set = false; val p = play; play = null; try { p?.release() } catch (e: Exception) { } }
    override fun onVisibilityChanged(visible: Boolean) { seen = visible; if (visible && (play == null || file().lastModified() != stamp) && surfaceHolder.surface?.isValid == true) begin(surfaceHolder) else go() }
    override fun onSurfaceDestroyed(holder: SurfaceHolder) { seen = false; end(); super.onSurfaceDestroyed(holder) }
    override fun onDestroy() { end(); super.onDestroy() }
  }
}
