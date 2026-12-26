// Live engines: RAJI, home help, film, stars and the feed. The words of their pages, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.craft.';
export const craftWords = (): LiveWords => ({
  /** the name of each admin value as a person sees it, by setting */
  label: {
    orbColour: $t(K + 'o_colour', 'Colour'), yesHoldTenths: $t(K + 'o_hold', 'How long to hold'), circlePen: $t(K + 'o_pen', 'Pen'), raceSpeed: $t(K + 'o_speed', 'Speed'), nightThings: $t(K + 'o_things', 'Things to do'), washJet: $t(K + 'o_jet', 'Size of the jet'), washDone: $t(K + 'o_done', 'Clean enough at (%)'),
    pointFault: $t(K + 'o_fault', 'Show the fault moving'), marksShake: $t(K + 'o_shake', 'How much the picture moves'), marksInk: $t(K + 'o_ink', 'Ink'), doorKnock: $t(K + 'o_knock', 'Knocking sound'), lampFirst: $t(K + 'o_light', 'Light'), lampBright: $t(K + 'o_bright', 'Brightness'),
    seatFriends: $t(K + 'o_friends', 'Friends together'), seatFilm: $t(K + 'o_film', 'On the screen'), filmDrift: $t(K + 'o_drift', 'How much the picture moves'), filmBars: $t(K + 'o_bars', 'Black film bars'), scoreBeat: $t(K + 'o_beat', 'Beat'), railTenths: $t(K + 'o_ride', 'Length of the ride'),
    foleySpeed: $t(K + 'o_film_speed', 'Speed of the film'), foleyHelp: $t(K + 'o_help', 'Play the sounds I missed'), crowdBeat: $t(K + 'o_beat', 'Beat'), rowBeat: $t(K + 'o_beat', 'Beat'), diveSpeed: $t(K + 'o_speed', 'Speed'), peakBest: $t(K + 'o_best', 'How much counts as the best'), wallCurve: $t(K + 'o_curve', 'How curved'), wallTurn: $t(K + 'o_turn', 'Turn slowly by itself'),
  },
  /** a field a person types into, by its `what` */
  typed: {},
  /** what the page draws itself: its English and ours */
  drawn: {
    Blue: $t(K + 'p_blue', 'Blue'), Rose: $t(K + 'p_rose', 'Rose'), Lime: $t(K + 'p_lime', 'Lime'), Pink: $t(K + 'p_pink', 'Pink'), 'Neon street': $t(K + 'p_neon_street', 'Neon street'),
    'Tap to talk': $t(K + 'p_tap_talk', 'Tap to talk'), Listening: $t(K + 'p_listening', 'Listening'), Thinking: $t(K + 'p_thinking', 'Thinking'), Answering: $t(K + 'p_answering', 'Answering'), 'Your microphone is off': $t(K + 'p_mic_off', 'Your microphone is off'), 'No connection': $t(K + 'p_no_net', 'No connection'), 'RAJI is an automated helper': $t(K + 'p_raji', 'RAJI is an automated helper'),
    'One request, one yes': $t(K + 'p_one_yes', 'One request, one yes'), 'What RAJI would do': $t(K + 'p_would', 'What RAJI would do'), Where: $t(K + 'p_where', 'Where'), Cost: $t(K + 'p_cost', 'Cost'), Hold: $t(K + 'p_hold', 'Hold'), 'Keep holding': $t(K + 'p_keep', 'Keep holding'), 'One moment': $t(K + 'p_moment', 'One moment'), Done: $t(K + 'p_done', 'Done'), 'It did not work': $t(K + 'p_failed', 'It did not work'), 'Nothing happens until you hold': $t(K + 'p_nothing', 'Nothing happens until you hold'),
    'Draw a circle around something': $t(K + 'p_circle', 'Draw a circle around something'), 'RAJI is looking': $t(K + 'p_looking', 'RAJI is looking'),
    Quickest: $t(K + 'p_quickest', 'Quickest'), Cheapest: $t(K + 'p_cheapest', 'Cheapest'), Shortest: $t(K + 'p_shortest', 'Shortest'), 'Tap the way you like': $t(K + 'p_tap_way', 'Tap the way you like'),
    'Draw your night': $t(K + 'p_draw_night', 'Draw your night'), Evening: $t(K + 'p_evening', 'Evening'), Night: $t(K + 'p_night', 'Night'), Late: $t(K + 'p_late', 'Late'), 'Keep drawing': $t(K + 'p_keep_drawing', 'Keep drawing'), 'High is loud, low is calm': $t(K + 'p_high', 'High is loud, low is calm'), ...nightWords(),
    Spotless: $t(K + 'p_spotless', 'Spotless'), '{n}% clean': $t(K + 'p_clean', '{n}% clean'),
    ...roomWords(), 'Blowing warm air?': $t(K + 'p_ac_q', 'Blowing warm air?'), 'Slow or noisy?': $t(K + 'p_fan_q', 'Slow or noisy?'), 'No signal?': $t(K + 'p_tv_q', 'No signal?'), 'Flickering?': $t(K + 'p_lamp_q', 'Flickering?'), 'A stain?': $t(K + 'p_sofa_q', 'A stain?'), 'Leaves falling?': $t(K + 'p_plant_q', 'Leaves falling?'), 'Out of order?': $t(K + 'p_shelf_q', 'Out of order?'), 'Dusty?': $t(K + 'p_floor_q', 'Dusty?'), 'Find help': $t(K + 'p_find', 'Find help'),
    'Draw on the thing': $t(K + 'p_draw_on', 'Draw on the thing'), Wipe: $t(K + 'p_wipe', 'Wipe'), '{n} marks': $t(K + 'p_marks', '{n} marks'),
    '{name} is at the door': $t(K + 'p_at_door', '{name} is at the door'), '{name} is on the way': $t(K + 'p_on_way', '{name} is on the way'), 'About {n} minutes away': $t(K + 'p_mins', 'About {n} minutes away'), 'The time is not known': $t(K + 'p_no_time', 'The time is not known'), 'The time they said has passed': $t(K + 'p_time_past', 'The time they said has passed'), 'The helper pressed “at the door”. Look before you open.': $t(K + 'p_look_first', 'The helper pressed “at the door”. Look before you open.'),
    'Film night': $t(K + 'p_film_night', 'Film night'), Party: $t(K + 'p_party', 'Party'), Morning: $t(K + 'p_morning', 'Morning'), Calm: $t(K + 'p_calm', 'Calm'), Rainy: $t(K + 'p_rainy', 'Rainy'),
    'Best for {n}': $t(K + 'p_best_for', 'Best for {n}'), '{n}° wide': $t(K + 'p_wide', '{n}° wide'), 'Row {r}, seat {n}': $t(K + 'p_seat_at', 'Row {r}, seat {n}'), Superb: $t(K + 'p_superb', 'Superb'), Good: $t(K + 'p_good', 'Good'), Fair: $t(K + 'p_fair', 'Fair'), 'Hard on the neck': $t(K + 'p_neck', 'Hard on the neck'),
    'What happens next?': $t(K + 'p_next', 'What happens next?'),
    Uneasy: $t(K + 'p_uneasy', 'Uneasy'), Storm: $t(K + 'p_storm', 'Storm'), small: $t(K + 'p_small', 'small'), open: $t(K + 'p_open', 'open'), huge: $t(K + 'p_huge', 'huge'), Strings: $t(K + 'p_strings', 'Strings'), Drums: $t(K + 'p_drums', 'Drums'), Piano: $t(K + 'p_piano', 'Piano'), Choir: $t(K + 'p_choir', 'Choir'),
    Rolling: $t(K + 'p_rolling', 'Rolling'), 'Drawing the path': $t(K + 'p_drawing', 'Drawing the path'), 'Draw a path here': $t(K + 'p_path', 'Draw a path here'),
    Step: $t(K + 'p_step', 'Step'), Door: $t(K + 'p_door', 'Door'), Horn: $t(K + 'p_horn', 'Horn'), Thunder: $t(K + 'p_thunder', 'Thunder'), Perfect: $t(K + 'p_perfect', 'Perfect'), Early: $t(K + 'p_early', 'Early'), 'No sound there': $t(K + 'p_no_sound', 'No sound there'), 'Silent clip': $t(K + 'p_silent', 'Silent clip'), '{n}% in time': $t(K + 'p_in_time', '{n}% in time'),
    Love: $t(K + 'p_love', 'Love'), Fire: $t(K + 'p_fire', 'Fire'), Laugh: $t(K + 'p_laugh', 'Laugh'), Clap: $t(K + 'p_clap', 'Clap'), Wow: $t(K + 'p_wow', 'Wow'), 'Everybody here runs the lights': $t(K + 'p_everybody', 'Everybody here runs the lights'), 'This live has ended': $t(K + 'p_ended', 'This live has ended'),
    Stage: $t(K + 'p_stage', 'Stage'), 'You can touch the stage': $t(K + 'p_touch', 'You can touch the stage'), 'In the middle of it': $t(K + 'p_middle_of', 'In the middle of it'), 'Easy, at the back': $t(K + 'p_back', 'Easy, at the back'),
    'Hold to fall in': $t(K + 'p_fall', 'Hold to fall in'), 'Picture {n}': $t(K + 'p_picture_n', 'Picture {n}'),
    'A lively part': $t(K + 'p_lively', 'A lively part'), 'Running past a calm part': $t(K + 'p_past', 'Running past a calm part'), 'The best short clips': $t(K + 'p_clips', 'The best short clips'), 'Length {n}': $t(K + 'p_length', 'Length {n}'),
    'Turn the wall, tap a photo': $t(K + 'p_wall', 'Turn the wall, tap a photo'), 'Open the post': $t(K + 'p_open_post', 'Open the post'),
  },
});
/** What an evening may hold, in the page's own order. */
export const nightNames = () => [$t(K + 'n_ride', 'Slow ride'), $t(K + 'n_coffee', 'Quiet coffee'), $t(K + 'n_samosa', 'Street samosa'), $t(K + 'n_film', 'A film'), $t(K + 'n_dinner', 'Big dinner'), $t(K + 'n_karaoke', 'Karaoke'), $t(K + 'n_dance', 'Dance floor'), $t(K + 'n_ice', 'Ice cream')];
const NIGHT = ['Slow ride', 'Quiet coffee', 'Street samosa', 'A film', 'Big dinner', 'Karaoke', 'Dance floor', 'Ice cream'];
const nightWords = () => { const n = nightNames(); return Object.fromEntries(NIGHT.map((w, i) => [w, n[i]])); };
/** The things of the drawn room, by their name on the page. */
export const roomNames = (): Record<string, string> => ({ ac: $t(K + 'r_ac', 'AC'), fan: $t(K + 'r_fan', 'Ceiling fan'), tv: $t(K + 'r_tv', 'TV'), lamp: $t(K + 'r_lamp', 'Lamp'), sofa: $t(K + 'r_sofa', 'Sofa'), plant: $t(K + 'r_plant', 'Plants'), shelf: $t(K + 'r_shelf', 'Shelf'), floor: $t(K + 'r_floor', 'Floor') });
const ROOM: Record<string, string> = { ac: 'AC', fan: 'Ceiling fan', tv: 'TV', lamp: 'Lamp', sofa: 'Sofa', plant: 'Plants', shelf: 'Shelf', floor: 'Floor' };
const roomWords = () => { const n = roomNames(); return Object.fromEntries(Object.entries(ROOM).map(([k, w]) => [w, n[k]])); };
