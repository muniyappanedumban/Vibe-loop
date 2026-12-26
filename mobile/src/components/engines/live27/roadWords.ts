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
    globeSway: $t(K + 'sway', 'Sway'), globeClose: $t(K + 'close_by', 'Fly close to the trip'), dreamHour: $t(K + 'hour10', 'Hour, in tenths'), goldenClouds: $t(K + 'clouds', 'Speed of the clouds'), balconySide: $t(K + 'view', 'View'), balconyFloor: $t(K + 'floor', 'Floor'),
    droneSpeed: $t(K + 'top_speed', 'Top speed'), droneLand: $t(K + 'land', 'Land'), filmStartHour: $t(K + 'hour10', 'Hour, in tenths'), filmDaySecs: $t(K + 'day_secs', 'Seconds a day, in tenths'),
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
    'about {n} km between the stops': $t(K + 'd_km', 'about {n} km between the stops'), Sea: $t(K + 'd_sea', 'Sea'), Snow: $t(K + 'd_snow', 'Snow'), Hills: $t(K + 'd_hills', 'Hills'), 'Night life': $t(K + 'd_nightlife', 'Night life'), Valley: $t(K + 'd_valley', 'Valley'), Coast: $t(K + 'd_coast', 'Coast'),
    'It feels like this': $t(K + 'd_feels', 'It feels like this'), 'A drawn place, not a real one': $t(K + 'd_drawn_place', 'A drawn place, not a real one'), 'No low sun on this way': $t(K + 'd_no_sun', 'No low sun on this way'), 'The golden side': $t(K + 'd_golden', 'The golden side'), 'The quiet side': $t(K + 'd_quiet_side', 'The quiet side'),
    'Left window': $t(K + 'd_left', 'Left window'), 'Right window': $t(K + 'd_right', 'Right window'), 'A drawn idea, not the view of a real room': $t(K + 'd_drawn_room', 'A drawn idea, not the view of a real room'), 'A drawn land': $t(K + 'd_drawn_land', 'A drawn land'), Move: $t(K + 'd_move_stick', 'Move'), 'Turn, rise': $t(K + 'd_turn', 'Turn, rise'),
  },
});
