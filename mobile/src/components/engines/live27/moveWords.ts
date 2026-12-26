// Live engines: people who move. The words of their page, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.move.';
/** The name of a movement as people see it; one this app does not know yet keeps its own. */
export const moveName = (m: string): string => (({
  Stand: $t(K + 'm_stand', 'Stand'), Sit: $t(K + 'm_sit', 'Sit'), Think: $t(K + 'm_think', 'Think'), Smile: $t(K + 'm_smile', 'Smile'), Laugh: $t(K + 'm_laugh', 'Laugh'), Nod: $t(K + 'm_nod', 'Nod'), Listen: $t(K + 'm_listen', 'Listen'),
  Wave: $t(K + 'm_wave', 'Wave'), 'Joined hands': $t(K + 'm_joined', 'Joined hands'), 'Hand on heart': $t(K + 'm_heart', 'Hand on heart'), 'Thumbs up': $t(K + 'm_thumb', 'Thumbs up'), 'High five': $t(K + 'm_five', 'High five'),
  Talk: $t(K + 'm_talk', 'Talk'), 'Talk lively': $t(K + 'm_lively', 'Talk lively'), 'Count on fingers': $t(K + 'm_count', 'Count on fingers'), 'Point here': $t(K + 'm_point', 'Point here'),
  Type: $t(K + 'm_type', 'Type'), 'Work at a table': $t(K + 'm_table', 'Work at a table'), Present: $t(K + 'm_present', 'Present'), Teach: $t(K + 'm_teach', 'Teach'), Walk: $t(K + 'm_walk', 'Walk'), Run: $t(K + 'm_run', 'Run'), 'Turn around': $t(K + 'm_turn', 'Turn around'),
  Cheer: $t(K + 'm_cheer', 'Cheer'), Clap: $t(K + 'm_clap', 'Clap'), 'Easy dance': $t(K + 'm_easy', 'Easy dance'), 'Bounce dance': $t(K + 'm_bounce', 'Bounce dance'), 'Circle dance': $t(K + 'm_circle', 'Circle dance'), 'Stick dance': $t(K + 'm_stick', 'Stick dance'), 'Shoulder dance': $t(K + 'm_shoulder', 'Shoulder dance'),
} as Record<string, string>)[m] ?? m);
export const moveWords = (): LiveWords => ({
  label: { movePlace: $t(K + 'l_place', 'Place'), moveNear: $t(K + 'l_near', 'How near'), moveCamera: $t(K + 'l_camera', 'Camera'), moveLight: $t(K + 'l_light', 'Light'), moveSpeed: $t(K + 'l_speed', 'Speed'), moveBeat: $t(K + 'l_beat', 'Beat of the dances'), moveEach: $t(K + 'l_each', 'Seconds for each movement'), moveHair: $t(K + 'l_hair', 'Long hair swings') },
  typed: {},
  drawn: { Studio: $t(K + 'd_studio', 'Studio'), Night: $t(K + 'd_night', 'Night'), Garden: $t(K + 'd_garden', 'Garden'), Party: $t(K + 'd_party', 'Party'), Whole: $t(K + 'd_whole', 'Head to toe'), Half: $t(K + 'd_half', 'Half'), Face: $t(K + 'd_face', 'Face'), Slow: $t(K + 'd_slow', 'Moves a little'), Still: $t(K + 'd_still', 'Stands still'), Round: $t(K + 'd_round', 'All the way round'), Day: $t(K + 'd_day', 'Day'), Evening: $t(K + 'd_evening', 'Evening'),
    ...Object.fromEntries(['Stand', 'Sit', 'Think', 'Smile', 'Laugh', 'Nod', 'Listen', 'Wave', 'Joined hands', 'Hand on heart', 'Thumbs up', 'High five', 'Talk', 'Talk lively', 'Count on fingers', 'Point here', 'Work at a table', 'Present', 'Teach', 'Walk', 'Run', 'Turn around', 'Cheer', 'Clap', 'Easy dance', 'Bounce dance', 'Circle dance', 'Stick dance', 'Shoulder dance'].map(m => [m, moveName(m)])) },
});
