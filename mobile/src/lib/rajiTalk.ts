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
