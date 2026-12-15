/** The media player everywhere: pure rules for the admin card (the server checks the same: backend media_player.py). */
export type Limits = { maxHeight: number; resumeDays: number };
export const SWITCHES: [string, string, string][] = [
  ['inAppPlayer', 'Player', 'The main switch. While it is off, every row below is off too.'],
  ['playerEverywhere', 'Player on every page', 'A small bar stays while people use other pages. The rows below need this one too.'],
  ['playerBackground', 'Background play and lock screen', 'Sound goes on when the app is left. Needs the next app version.'],
  ['playerWindow', 'Small window over other apps', 'Needs the next app version.'],
  ['playerOpenWith', 'Videos and songs on the phone', 'Files stay on the phone. "Open with LoopVib" needs the next app version.'],
  ['playerCalls', 'Play during LoopVib calls', 'Each person also chooses it for themselves; it starts off.'],
  ['playerNext', 'What to play next', 'From the list the person opened.'],
  ['playerRaji', 'RAJI in the player', 'RAJI asks; the person taps yes or no.'],
  ['playerFormats', 'More movie files', 'MKV, AVI and others that the phone can\'t open by itself. Needs the next app version.'],
  ['playerTv', 'Play on a TV', 'Chromecast, and AirPlay on iPhone. Needs the next app version.']];
export const HEIGHTS = [360, 480, 720, 1080, 2160];
/** null = fine to save, else what to fix. */
export const limitsError = (l: Limits): string | null => !HEIGHTS.includes(l.maxHeight) ? 'Choose a picture size from the list' : !Number.isInteger(l.resumeDays) || l.resumeDays < 1 || l.resumeDays > 365 ? 'Days to remember a place: a whole number from 1 to 365' : null;
export const limitChanges = (a: Limits, b: Limits) => [...(a.maxHeight !== b.maxHeight ? [`Highest picture: ${a.maxHeight} to ${b.maxHeight}`] : []), ...(a.resumeDays !== b.resumeDays ? [`Days a place is kept: ${a.resumeDays} to ${b.resumeDays}`] : [])];
