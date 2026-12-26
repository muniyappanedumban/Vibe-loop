/** UX 43: what a person changed in a form and has not saved yet, for every settings form of the admin (formWatch.ts reads the page, FormChanges.tsx shows it).
 *  Pure; K is a field. test/formMemory.test.ts. */
export type Row = { label: string; was: string; now: string };
/** was: when the form was opened. last: when it was last looked at. mine: the fields that count as changed. */
export type Memory<K> = { was: Map<K, string>; last: Map<K, string>; mine: Set<K> };
export const memory = <K>(now: Map<K, string>): Memory<K> => ({ was: new Map(now), last: new Map(now), mine: new Set() });

/** What happened since the last look. typed: into a field (others may follow from it). choice: a list or one of several was chosen. press: a button. back: a button that puts things
 *  back or opens another item. none: nothing by a person (an answer from the server, time). */
export type Cause<K> = { kind: 'typed' | 'press' | 'back' | 'none' } | { kind: 'choice'; by: K };
/** Looks at the form again. Values that changed on their own mean that another item was loaded into the form (a plan was chosen, a save came back): then it starts afresh from what stands there. */
export function look<K>(m: Memory<K>, now: Map<K, string>, c: Cause<K>): Memory<K> {
  const changed = [...now].filter(([k, v]) => m.last.has(k) && m.last.get(k) !== v).map(([k]) => k);
  const loaded = c.kind === 'typed' ? false : c.kind === 'press' ? changed.length > 1 : c.kind === 'choice' ? changed.some(k => k !== c.by) : changed.length > 0;
  if (loaded) return memory(now);
  const was = new Map(m.was), mine = new Set([...m.mine, ...changed]);
  for (const [k, v] of now) if (!was.has(k)) was.set(k, v);      // a field that appeared later: the value it came with
  for (const k of [...mine]) if (!now.has(k)) mine.delete(k);      // no longer on the page
  return { was, last: new Map(now), mine };
}
export const rows = <K>(m: Memory<K>, now: Map<K, string>, label: (k: K) => string): Row[] =>
  [...m.mine].filter(k => now.has(k) && now.get(k) !== m.was.get(k)).map(k => ({ label: label(k), was: m.was.get(k)!, now: now.get(k)! })).filter(r => r.label);

/** A button that saves a form (not one that adds, sends or tries something). */
export const saves = (words: string): boolean => /^(save|apply|update|set\b|publish|confirm|review and|send for approval|ask for)/i.test(words.trim());
/** A button that puts the form back, or opens another item in it. */
export const goesBack = (words: string): boolean => /^(discard|cancel|reset|undo|back|close|edit|open|change|load|choose|pick|new|next|previous|show)\b/i.test(words.trim());
/** Fields that are not a setting: a search, a filter, or the reason itself. */
export const notASetting = (label: string): boolean => /^(why|reason|note\b|search|find\b|filter|sort|type .+ to confirm)/i.test(label.trim());
/** A key or a password is never shown, only that there is a new one. */
export const hidden = (label: string): boolean => /\b(secret|password|token|key|pin)\b/i.test(label);
export const cut = (v: string): string => { const s = v.replace(/\s+/g, ' ').trim(); return !s ? 'Empty' : s.length > 80 ? s.slice(0, 79) + '…' : s; };
/** A form in which every text field was empty is for something new: there is no "before". */
export const isNew = (texts: string[]): boolean => texts.length > 0 && texts.every(t => !t.trim());
