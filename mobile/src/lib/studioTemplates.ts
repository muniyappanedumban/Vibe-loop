// Ready-made films: the small sums of the page (tested). The film itself is put together by the server (studio_templates.py).
export type Spot = { key: string; when: 'start' | 'end' | 'all' | 'first' | 'last'; x: number; y: number; scale: number; color: string };
export type Card = { id: string; name: string; use: string; shape: string; least: number; most: number; sec: number; asks: { key: string; label: string; hint: string }[]; texts: Spot[]; /** drawn people in it (avatarUse, OFF), and what they say */ people?: number; say?: { label: string; hint: string; most: number } };
export type Put = { url: string; name: string; kind: 'video' | 'image'; dur: number };
/** How many clips are still missing. */
export const enough = (t: Pick<Card, 'least'>, n: number) => Math.max(0, t.least - n);
/** The words of the first picture, never two on one height. */
export function places(t: Card): (Spot & { label: string })[] {
  const out: (Spot & { label: string })[] = [];
  for (const s of [...t.texts].sort((a, b) => Number(a.when === 'end' || a.when === 'last') - Number(b.when === 'end' || b.when === 'last'))) if (!out.some(o => Math.abs(o.y - s.y) < 0.1 || o.key === s.key)) out.push({ ...s, label: t.asks.find(a => a.key === s.key)?.label ?? '' });
  return out;
}
export const move = <T,>(xs: T[], i: number): T[] => (i < 1 || i >= xs.length ? xs : [...xs.slice(0, i - 1), xs[i], xs[i - 1], ...xs.slice(i + 1)]);

// ---- films with a person (avatarUse, OFF)
export type Turn = { who: 0 | 1; text: string };
/** "Meena: Did you eat?": who says what. A line without a name goes on with the one before; a third name is one too many, and so is a 17th turn. */
export function turnsOf(text: string): { names: string[]; turns: Turn[]; bad: 'third' | 'many' | null } {
  const names: string[] = [], turns: Turn[] = []; let bad: 'third' | 'many' | null = null;
  for (const l of text.split(/\n+/).map(x => x.trim()).filter(Boolean)) {
    const m = /^([^:]{1,20}):\s*(.+)$/.exec(l), last = turns[turns.length - 1]; if (!m) { if (last) last.text = `${last.text} ${l}`; else { if (!names.length) names.push(''); turns.push({ who: 0, text: l }); } continue; }
    const n = m[1].trim(); let k = names.indexOf(n); if (k < 0) { if (names.length > 1) { bad = 'third'; continue; } k = names.push(n) - 1; }
    if (last?.who === k) last.text = `${last.text} ${m[2]}`; else turns.push({ who: k as 0 | 1, text: m[2] });
  }
  return { names, turns, bad: bad ?? (turns.length > 16 || turns.some(t => t.text.length > 600) ? 'many' : null) };
}
export type Chosen = { files: Put[]; words: Record<string, string>; who: { who: string; wear: string; name: string }[]; say: string; voice: { url: string; sec: number; lines: { at: number; until: number; text: string; turn?: number }[] } | null; fall: { what: string; colours: string[]; many: number } | null; fest?: string | null; ready?: { fest: string; who: string; lang: string } | null };
/** What is sent to be put together. Clothes, a background, falling shapes and a voice are only in it when the person chose them. */
export function filmBody(t: Pick<Card, 'people'>, c: Chosen): object {
  if (!t.people) return { files: c.files, words: c.words }; const p = c.who.slice(0, t.people), say = c.say.trim();
  return { files: c.files, words: c.words, who: p.map(x => x.who), wear: p.map(x => x.wear), names: p.map(x => x.name.slice(0, 40)), say, ...(t.people > 1 ? { speakers: turnsOf(say).turns.slice(0, 16).map(x => x.who) } : {}),
    ...(c.voice ? { voice: { url: c.voice.url, sec: c.voice.sec, lines: c.voice.lines.map(l => ({ at: l.at, until: l.until, text: l.text.slice(0, 300), turn: l.turn ?? 0 })) } } : {}), ...(c.fall ? { fall: { what: c.fall.what, colours: c.fall.colours, many: c.fall.many } } : {}), ...(c.fest ? { fest: c.fest } : {}), ...(c.ready ? { ready: c.ready } : {}) };
}
