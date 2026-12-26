/** "Make it better", word by word (features.rajiMarks; the server's rji_assist.marks). Joined, the "now" parts are the new text and the "was" parts the person's own. */
export type Mark = { op: 'same' | 'change' | 'add' | 'gone'; was: string; now: string };

/** The text with only the changes the person kept. left: the numbers of the parts they left as they were. */
export const joined = (marks: Mark[], left: number[]): string => marks.map((m, i) => (m.op === 'same' || left.includes(i) ? m.was : m.now)).join('').trim();

export const changes = (marks: Mark[]): number => marks.filter(m => m.op !== 'same').length;

/** Languages for "several at once": each once, most at most, a second tap takes it out. */
export const pickSome = (now: string[], id: string, most = 8): string[] => (now.includes(id) ? now.filter(x => x !== id) : now.length < most ? [...now, id] : now);

/** Move one entry of a list up (-1) or down (1). Outside the list nothing moves. */
export function moved<X>(list: X[], at: number, by: -1 | 1): X[] {
  const to = at + by; if (at < 0 || to < 0 || at >= list.length || to >= list.length) return list;
  const out = [...list]; [out[at], out[to]] = [out[to], out[at]]; return out;
}
