// RAJI on a call (owner 15 Dec, calls screens 18, 19, 38, 39). Pure helpers, no react-native here (tests load this file).
// RAJI joins only after BOTH people said yes on this call; the sign shows on both screens the whole time; no sound leaves the phone.
export type RajiCallState = { callId: string; on: boolean; askedBy: string | null; yes: string[]; parts: string[]; sign: string | null; words: number; noWords?: string[] };
export type Heard = { who: string; text: string; translated?: string | null; to?: string };
export type Summary = { points: string[]; todos: { who: string | null; text: string }[]; kept: string | null; say?: string };

/** What the layer shows for me: nothing, a button to ask, my question waiting, the other person's question, or RAJI on. */
export function view(s: RajiCallState | null, me: string): 'none' | 'ask' | 'waiting' | 'question' | 'on' {
  if (!s) return 'none';
  if (s.on) return 'on';
  if (s.askedBy && s.askedBy !== me && !s.yes.includes(me)) return 'question';
  if (s.askedBy === me) return 'waiting';
  return 'ask';
}

/** Only captions were asked for: RAJI isn't on this call, so his name isn't said. */
export const onlyCaptions = (parts: string[]) => parts.length === 1 && parts[0] === 'captions';

/** My phone listens only while this is true: both said yes, the phone can, and I'm not muted. A muted person is never turned into words. */
export const listens = (s: RajiCallState | null, can: boolean, muted: boolean) => !!s?.on && can && !muted;

/** Reading speech during a call works only where the app records for the reader itself: Android 13 (33) and newer. Older ones give another app silence during a call; an iPhone would change the sound of the call. */
export const callReads = (os: string, version: number | string) => os === 'android' && Number(version) >= 33;

/** Keep the last few heard lines for the caption strip. */
export function addHeard(list: Heard[], h: Heard, most = 4): Heard[] { return [...list, h].slice(-most); }

/** The line shown for a heard sentence: the translation when there is one, else the words. */
export const lineOf = (h: Heard) => (h.translated ? h.translated : h.text);
