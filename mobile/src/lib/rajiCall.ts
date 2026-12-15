// RAJI on a call (owner 15 Dec, calls screens 18, 19, 38, 39). Pure helpers, no react-native here (tests load this file).
// RAJI joins only after BOTH people said yes on this call; the sign shows on both screens the whole time; no sound leaves the phone.
export type RajiCallState = { callId: string; on: boolean; askedBy: string | null; yes: string[]; parts: string[]; sign: string | null; words: number };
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

/** Keep the last few heard lines for the caption strip. */
export function addHeard(list: Heard[], h: Heard, most = 4): Heard[] { return [...list, h].slice(-most); }

/** The line shown for a heard sentence: the translation when there is one, else the words. */
export const lineOf = (h: Heard) => (h.translated ? h.translated : h.text);
