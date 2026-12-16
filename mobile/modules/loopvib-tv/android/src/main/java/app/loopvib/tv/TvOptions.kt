package app.loopvib.tv

import android.content.Context
import com.google.android.gms.cast.CastMediaControlIntent
import com.google.android.gms.cast.framework.CastOptions
import com.google.android.gms.cast.framework.OptionsProvider
import com.google.android.gms.cast.framework.SessionProvider
import com.google.android.gms.cast.framework.media.CastMediaOptions

/** Google's own free player on the TV, so nothing is registered or paid. No notification of its own: the app's player is the remote. */
class TvOptions : OptionsProvider {
  override fun getCastOptions(context: Context): CastOptions = CastOptions.Builder()
    .setReceiverApplicationId(CastMediaControlIntent.DEFAULT_MEDIA_RECEIVER_APPLICATION_ID)
    .setCastMediaOptions(CastMediaOptions.Builder().setNotificationOptions(null).setMediaSessionEnabled(false).build())
    .setResumeSavedSession(false)
    .setEnableReconnectionService(false)
    .setStopReceiverApplicationWhenEndingSession(true)
    .build()
  override fun getAdditionalSessionProviders(context: Context): List<SessionProvider>? = null
}
