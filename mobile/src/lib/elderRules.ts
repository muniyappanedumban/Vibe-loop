// Elder Mode: the small rules, pure, so they can be tested.
export const partOfDay = (h: number): 'morning' | 'afternoon' | 'evening' => h >= 4 && h < 12 ? 'morning' : h >= 12 && h < 17 ? 'afternoon' : 'evening';
/** The big home is shown while the switch is on, the person chose it, and they did not open the full app. */
export const elderHome = (feature: boolean, d: { on: boolean } | null, full: boolean) => feature && d?.on === true && !full;
type M = { id: string; from: string; kind: string; deleted?: boolean; text?: string; plain?: string };
/** What to read aloud: the newest message if somebody else wrote it and it was not there before. Never an old one, never mine. */
export const toRead = (msgs: M[], last: string | null): { id: string; words: string } | null => {
  const m = msgs[msgs.length - 1]; if (!m || m.id === last || m.from === 'me' || m.deleted || m.kind !== 'text') return null;
  const words = (m.plain ?? m.text ?? '').trim(); return words ? { id: m.id, words: words.slice(0, 600) } : null; };
