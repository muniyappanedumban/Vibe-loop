/** Clear sound and picture: pure rules for the admin card (the server checks the same: backend clear_sound.py). */
export type Range = { volumeMax: number; headphonesMax: number; volumeStep: number; volumeStart: number; pictureMax: number; pictureStep: number };
export const SWITCHES: [string, string, string][] = [
  ['clearSound', 'Clear sound and picture', 'The main switch. While it is off, every row below is off too.'],
  ['clearCalls', 'Clean voice in calls', 'People choose Off, Normal or Strong.'],
  ['soundModes', 'Sound modes', 'Normal, Headset and Travel.'],
  ['soundBoost', 'Louder calls', 'Volume above normal, inside the range below.'],
  ['clearEdit', 'Clean sound while editing', 'Background noise and equaliser when a video is made.'],
  ['clearPicture', 'Clear picture', 'Editing, calls and videos.'],
  ['soundCompare', 'Hear before and after', 'Plays 8 seconds of a video as filmed and with the choices.'],
  ['clearNotes', 'Cleaner voice notes', 'Less background noise before a voice note is sent.'],
  ['soundWatch', 'Equaliser and volume while watching', 'Videos and stories. Needs the next app version.'],
  ['headsetDetect', 'Find a headset automatically', 'Uses the Headset mode and its lower volume limit. Needs the next app version.'],
  ['strongClean', 'Strongest voice clean-up', 'RNNoise on Android, Voice Isolation on iPhone. Needs the next app version.'],
  ['noiseControl', 'Noise control', 'People pick Quiet, Busy or Very loud; voices get louder and clearer. Only headphones can block outside noise.'],
  ['rjiSound', 'RAJI may offer sound changes', 'RAJI asks; the person taps yes or no.']];
export const FIELDS: [keyof Range, string, number, number, number][] = [
  ['volumeMax', 'Highest volume (%)', 100, 200, 5], ['headphonesMax', 'Highest volume when with a headset or at the ear (%)', 100, 200, 5], ['volumeStep', 'Each tap changes volume by (%)', 5, 25, 5], ['volumeStart', 'Volume at the start (%)', 50, 100, 5],
  ['pictureMax', 'Strongest clear picture (%)', 50, 200, 10], ['pictureStep', 'Picture choices are this far apart (%)', 10, 50, 5]];
/** null = fine to save, else what to fix. */
export function rangeError(r: Range): string | null {
  for (const [k, l, lo, hi] of FIELDS) if (!Number.isInteger(r[k]) || r[k] < lo || r[k] > hi) return `${l}: a whole number from ${lo} to ${hi}`;
  return r.headphonesMax > r.volumeMax ? 'The limit for a headset can\'t be above the highest volume' : null;
}
export const rangeChanges = (was: Range, now: Range) => FIELDS.filter(([k]) => was[k] !== now[k]).map(([k, l]) => `${l}: ${was[k]} to ${now[k]}`);
export const loud = (r: Range) => r.headphonesMax > 150;
