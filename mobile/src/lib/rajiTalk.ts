// "Talk with RAJI" (release 23, switch rajiTalk, OFF): the rules of the call-like screen, apart from the screen so they can be tested.
// This is a talk between one person and RAJI, not a phone call: nobody else is on it and no sound is sent or kept.
export type TalkState = 'ended' | 'muted' | 'thinking' | 'speaking' | 'listening' | 'offline';
export function talkState(x: { live: boolean; muted: boolean; busy: boolean; speaking: boolean; offline: boolean }): TalkState {
  if (!x.live) return 'ended'; if (x.offline) return 'offline'; if (x.speaking) return 'speaking'; if (x.busy) return 'thinking'; return x.muted ? 'muted' : 'listening';
}
/** The microphone is open only while RAJI waits for the person: never while muted, while RAJI speaks (it would hear itself) or after the end. */
export const micOpen = (s: TalkState) => s === 'listening';
export const clock = (sec: number) => { const s = Math.max(0, Math.floor(sec)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${r}` : `${m}:${r}`; };
const BYE = /^(bye|goodbye|bye bye|stop|end|end (the )?(call|talk)|band karo|bas|podhum|nandri)( raji)?[.!]?$/i;
export const saysBye = (t: string) => BYE.test(t.trim());

// ---- speaking over RAJI (switch rajiTalkOver, OFF) ----
const bare = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{M}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean);
const HALT = new Set(['wait', 'stop', 'raji', 'ruko', 'roko', 'nillu', 'niruthu', 'रुको', 'நில்லு', 'நிறுத்து']);
/** While RAJI speaks, the phone's microphone also hears RAJI. What was heard, without RAJI's own words in front; null while it is only RAJI. One word is enough when it means stop. */
export function heardOver(heard: string, spoken: string): string | null {
  const own = new Set(bare(spoken)), w = heard.trim().split(/\s+/).filter(x => bare(x).length), fresh = w.map(x => bare(x).some(y => !own.has(y))); const first = fresh.indexOf(true); if (first < 0) return null;
  const mine = w.slice(first), n = fresh.filter(Boolean).length; if (mine.some(x => bare(x).some(y => HALT.has(y) && !own.has(y)))) return mine.join(' ');
  if (bare(spoken).join('').includes(bare(mine.join(' ')).join(''))) return null;      // the same sounds, cut into words another way
  return n >= 2 && n * 2 >= mine.length ? mine.join(' ') : null;
}
/** "Wait, move it to 6" is asked as "move it to 6"; only "wait" asks nothing: RAJI is quiet and listens. */
export const afterHalt = (t: string) => { const w = t.trim().split(/\s+/); while (w.length && bare(w[0]).every(x => HALT.has(x))) w.shift(); return w.join(' '); };

// ---- a day and an hour as a person types them, in this phone's time ----
export function paperAt(day: string, hour: string): number | null {
  const d = day.trim().match(/^(\d{1,2})[/. -](\d{1,2})[/. -](\d{4})$/), h = hour.trim().match(/^(\d{1,2})(?:[:.](\d{2}))?$/); if (!d || !h || +h[1] > 23 || +(h[2] ?? 0) > 59) return null;
  const t = new Date(+d[3], +d[2] - 1, +d[1], +h[1], +(h[2] ?? 0)); return t.getDate() === +d[1] && t.getMonth() === +d[2] - 1 ? t.getTime() : null;
}
export const paperDay = (at: number) => { const t = new Date(at), p = (n: number) => String(n).padStart(2, '0'); return { day: `${p(t.getDate())}/${p(t.getMonth() + 1)}/${t.getFullYear()}`, hour: `${t.getHours()}:${p(t.getMinutes())}` }; };
