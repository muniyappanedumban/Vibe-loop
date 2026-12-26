// Live engines: calls, street and the way home. The words of their pages, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.city.';
export const cityWords = (): LiveWords => ({
  label: {
    windowFog: $t(K + 'fog', 'How fast it gets foggy'), stageFilm: $t(K + 'film', 'Film'), stageSecs: $t(K + 'cam_secs', 'Seconds until the next camera'), streetFade: $t(K + 'fade', 'How fast the light fades'), walkFriends: $t(K + 'friends', 'Friends'), walkAskSecs: $t(K + 'ask_secs', 'Seconds to answer'),
    walkLostSecs: $t(K + 'lost_secs', 'Seconds of silence'), walkRestSecs: $t(K + 'rest_secs', 'Seconds of rest'), fanLights: $t(K + 'lights', 'Lights shown'), reelSecs: $t(K + 'shot_secs', 'Seconds for each shot'), keyHour: $t(K + 'hour10', 'Hour, in tenths'),
  },
  typed: { craft: $t(K + 'craft', 'Your craft, like Painter') },
  drawn: {
    '{name} is writing': $t(K + 'd_writing', '{name} is writing'), 'Only you see it now': $t(K + 'd_only_you', 'Only you see it now'), 'They can see it too': $t(K + 'd_they_see', 'They can see it too'), 'Write on the glass': $t(K + 'd_write', 'Write on the glass'),
    'Night train': $t(K + 'd_night_train', 'Night train'), 'First light': $t(K + 'd_first_light', 'First light'), 'Old studio': $t(K + 'd_old_studio', 'Old studio'), Close: $t(K + 'd_close', 'Close'), Medium: $t(K + 'd_medium', 'Medium'), 'Very close': $t(K + 'd_very_close', 'Very close'), Wide: $t(K + 'd_wide', 'Wide'),
    'Tap for the next camera': $t(K + 'd_next_cam', 'Tap for the next camera'), 'This live has ended': $t(K + 'd_over', 'This live has ended'), '{n} reaction so far': $t(K + 'd_reaction', '{n} reaction so far'), '{n} reactions so far': $t(K + 'd_reactions', '{n} reactions so far'), 'Tap to send your light': $t(K + 'd_tap_light', 'Tap to send your light'),
    'can not': $t(K + 'd_cannot', 'can not'), 'no answer yet': $t(K + 'd_no_answer', 'no answer yet'), 'Friends you choose stay with you': $t(K + 'd_choose', 'Friends you choose stay with you'), 'You are near the place you named': $t(K + 'd_near', 'You are near the place you named'), 'You are holding the button': $t(K + 'd_holding', 'You are holding the button'),
    'You said you are fine': $t(K + 'd_fine', 'You said you are fine'), 'Are you all right?': $t(K + 'd_all_right', 'Are you all right?'), 'Nobody holds the button now': $t(K + 'd_free', 'Nobody holds the button now'), 'We wrote to your friends': $t(K + 'd_wrote', 'We wrote to your friends'), 'Nobody is reached yet': $t(K + 'd_not_yet', 'Nobody is reached yet'), 'We wrote to your friends: your phone was silent': $t(K + 'd_silent2', 'We wrote to your friends: your phone was silent'), 'We cannot reach your friends now': $t(K + 'd_down', 'We cannot reach your friends now'),
    'No connection right now': $t(K + 'd_no_net', 'No connection right now'), 'If you let go we ask you first, for {n} seconds': $t(K + 'd_ask_first', 'If you let go we ask you first, for {n} seconds'), 'Then we write to your friends': $t(K + 'd_then_write', 'Then we write to your friends'), 'After about {n} seconds we write to your friends': $t(K + 'd_after2', 'After about {n} seconds we write to your friends'),
    'We ask again in {n} seconds': $t(K + 'd_ask_again', 'We ask again in {n} seconds'), 'Call 112 or somebody you know': $t(K + 'd_call112', 'Call 112 or somebody you know'), '{n} minute is left': $t(K + 'd_minute', '{n} minute is left'), '{n} minutes are left': $t(K + 'd_minutes', '{n} minutes are left'), 'A drawn town, not your real way': $t(K + 'd_drawn_town', 'A drawn town, not your real way'),
    'A follower': $t(K + 'd_follower', 'A follower'), follower: $t(K + 'd_one_follower', 'follower'), followers: $t(K + 'd_followers', 'followers'), '{n} lights are drawn': $t(K + 'd_lights', '{n} lights are drawn'), 'by {name}': $t(K + 'd_by', 'by {name}'), 'Choose photos of your own work': $t(K + 'd_own_work', 'Choose photos of your own work'),
    'The photo is real, the light is drawn': $t(K + 'd_real_photo', 'The photo is real, the light is drawn'), 'There is no photo of this stay': $t(K + 'd_no_photo', 'There is no photo of this stay'), 'Tap the key': $t(K + 'd_tap_key', 'Tap the key'), 'Turn the key to the right': $t(K + 'd_turn_key', 'Turn the key to the right'), 'A picture only. It opens no real door': $t(K + 'd_no_door', 'A picture only. It opens no real door'),
  },
});
/** The film and the camera of a video call, which the app draws itself. */
export const camName = (k: string) => cityWords().drawn[k] ?? k;
