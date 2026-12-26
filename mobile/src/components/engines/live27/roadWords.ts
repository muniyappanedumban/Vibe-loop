// Live engines: the chat, the trip and the ride. The words of their pages, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.road.';
export const roadWords = (): LiveWords => ({
  /** the name of each admin value as a person sees it, by setting */
  label: {
    cinemaPace: $t(K + 'pace', 'Pace'), cinemaBars: $t(K + 'bars', 'Film bars'), cinemaRain: $t(K + 'rain', 'Rain'), roundFollow: $t(K + 'follow', 'Turn to the speaker'), roundLamp: $t(K + 'lamp', 'Lamp'),
    nightDinner: $t(K + 'min_dinner', 'Minutes for dinner'), nightFilm: $t(K + 'min_film', 'Minutes for the film'), nightRideHome: $t(K + 'min_ride', 'Minutes for the ride home'), alivePace: $t(K + 'pace', 'Pace'),
    stuffWobble: $t(K + 'wobble', 'Wobble'), stuffByWords: $t(K + 'by_words', 'Chosen from the words'), touchSecs: $t(K + 'touch_secs', 'Tenths of a second'), windowsRain: $t(K + 'rain', 'Rain'),
  },
  /** a field a person types into, by its `what` */
  typed: { alive: $t(K + 'type_here', 'Type a line, slow and fast') },
  /** what the page draws itself: its English and ours */
  drawn: {
    You: $t(K + 'd_you', 'You'), '{name} is speaking': $t(K + 'd_speaking', '{name} is speaking'), 'You are speaking': $t(K + 'd_you_speak', 'You are speaking'), 'Nobody is speaking': $t(K + 'd_nobody', 'Nobody is speaking'),
    Dinner: $t(K + 'dinner', 'Dinner'), Film: $t(K + 'film', 'Film'), 'Ride home': $t(K + 'ride', 'Ride home'), 'no time': $t(K + 'd_no_time', 'no time'), 'Your hours are in. Now the others': $t(K + 'd_others', 'Your hours are in. Now the others'), 'No time together yet': $t(K + 'd_no_common', 'No time together yet'),
    'Free together so far: {a} to {b}': $t(K + 'd_so_far', 'Free together so far: {a} to {b}'), 'Everyone is free {a} to {b}': $t(K + 'd_everyone', 'Everyone is free {a} to {b}'), '{n} still to answer': $t(K + 'd_wait', '{n} still to answer'),
    fast: $t(K + 'd_fast', 'fast'), 'slow and heavy': $t(K + 'd_slow', 'slow and heavy'), Steel: $t(K + 'd_steel', 'Steel'), Velvet: $t(K + 'd_velvet', 'Velvet'), Wood: $t(K + 'd_wood', 'Wood'), 'Tap a message to change it': $t(K + 'd_tap_msg', 'Tap a message to change it'),
    Together: $t(K + 'd_together', 'Together'), 'is not here yet': $t(K + 'd_not_here', 'is not here yet'), 'touches the same place': $t(K + 'd_same_place', 'touches the same place'), 'is touching the glass': $t(K + 'd_touching', 'is touching the glass'), 'is here': $t(K + 'd_here', 'is here'),
    'Move to the same place': $t(K + 'd_move', 'Move to the same place'), 'Hold the glass at the same place': $t(K + 'd_hold', 'Hold the glass at the same place'), '{name} is online': $t(K + 'd_online', '{name} is online'), 'Open the chat': $t(K + 'open_chat', 'Open the chat'),
    '{n} friend is online': $t(K + 'd_one_online', '{n} friend is online'), '{n} friends are online': $t(K + 'd_n_online', '{n} friends are online'), 'No friend is online right now': $t(K + 'd_none_online', 'No friend is online right now'),
  },
});
