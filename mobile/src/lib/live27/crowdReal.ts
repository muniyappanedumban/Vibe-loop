// Live engines: the crowd and the talk. What the app already has, turned into what a page draws. Pure (test/live27.crowd.test.ts): no network, no words of its own.
export type PollData = { q: string; options: { text: string; votes: number }[]; mine: number; open: boolean; shown: boolean };
const DAY = 86400_000;
const cut = (s: unknown, n: number) => String(s ?? '').replace(/\s+/g, ' ').trim().slice(0, n);
/** A poll of any place, as tanks or two captions. Counts this person may not see yet don't go to the page at all. */
export function pollOf(q: string, options: { text: string; votes?: number }[], mine: number | null | undefined, open: boolean, shown: boolean): PollData | null {
  const o = (options ?? []).map(x => ({ text: cut(x.text, 60), votes: shown ? Math.max(0, Number(x.votes) || 0) : 0 }));
  return o.length >= 2 && o.length <= 6 && o.every(x => x.text) ? { q: cut(q, 120), options: o, mine: typeof mine === 'number' ? mine : -1, open, shown } : null;
}
type M = { from: string; at: number; deleted?: boolean; automatic?: boolean; kind?: string };
/** Messages of each member on this phone in the last 7, 30 and 90 days, the busiest first. Counts only, never words. */
export function towersOf(members: { id: string; name: string }[], msgs: M[], me: string | null, now: number): { name: string; n: [number, number, number] }[] {
  const by = new Map<string, [number, number, number]>();
  for (const m of msgs ?? []) { if (m.deleted || m.automatic || m.kind === 'system') continue; const age = (now - m.at) / DAY; if (age > 90 || age < -1) continue; const id = m.from === 'me' && me ? me : m.from, n = by.get(id) ?? [0, 0, 0]; if (age <= 7) n[0]++; if (age <= 30) n[1]++; n[2]++; by.set(id, n); }
  return members.map(p => ({ name: cut(p.name, 40), n: by.get(p.id) ?? (p.id === 'me' && me ? by.get(me) : undefined) ?? [0, 0, 0] as [number, number, number] })).filter(p => p.name).sort((a, b) => b.n[2] - a.n[2]).slice(0, 24);
}
type Live = { id: string; title: string; mode?: string; host?: { name?: string } | null; peakViewers?: number | null };
/** What is live now, as stations. */
export const stationsOf = (rows: Live[], by: string) => rows.filter(v => v.id && cut(v.title, 80)).slice(0, 8).map(v => ({ id: v.id, name: cut(v.title, 80), line: v.host?.name ? by.replace('{name}', cut(v.host.name, 40)) : '', voice: v.mode === 'audio' }));
/** Only the voice rooms; `big` is the share of the fullest one at its peak. */
export function roomsOf(rows: Live[], by: string) { const L = rows.filter(v => v.mode === 'audio' && cut(v.title, 80)).slice(0, 6), top = Math.max(1, ...L.map(v => v.peakViewers || 0)); return L.map(v => ({ id: v.id, name: cut(v.title, 80), line: v.host?.name ? by.replace('{name}', cut(v.host.name, 40)) : '', big: (v.peakViewers || 0) / top })); }
/** Three true hints about a title, without saying it. `w`: the words in this phone's language. */
export function hintsOf(title: string, kind: string, w: { movie: string; show: string; one: string; many: string; starts: string }): string[] {
  const t = cut(title, 120), n = t.split(' ').length; return [kind === 'show' ? w.show : w.movie, n === 1 ? w.one : w.many.replace('{n}', String(n)), w.starts.replace('{x}', ([...t][0] ?? '').toUpperCase())];
}
/** Replies as stars: each knows which one it answers; a parent stands before its answers. Comments without words have no star of their own to read. */
export function starsOf(items: { id: string; text: string; replyTo?: string | null; at: number; user?: { name?: string } | null }[], someone: string) {
  const L = [...items].sort((a, b) => a.at - b.at).slice(-160), at = new Map(L.map((c, i) => [c.id, i]));
  return L.map((c, i) => { const p = c.replyTo ? at.get(c.replyTo) : undefined; return { p: p !== undefined && p < i ? p : -1, who: cut(c.user?.name, 40) || someone, text: cut(c.text, 160) || '…' }; });
}
type Take = { argument: string; backers: number };
/** A take duel on the floor: the counts, and the arguments from both sides by turns, the most backed first. */
export function floorOf(d: { statement: string; sideA: string; sideB: string; countA: number; countB: number; topA?: Take[]; topB?: Take[] }) {
  const a = [...(d.topA ?? [])].sort((x, y) => y.backers - x.backers).slice(0, 4), b = [...(d.topB ?? [])].sort((x, y) => y.backers - x.backers).slice(0, 4), top: { text: string; b: boolean }[] = [];
  for (let i = 0; i < 4; i++) { if (a[i]) top.push({ text: cut(a[i].argument, 240), b: false }); if (b[i]) top.push({ text: cut(b[i].argument, 240), b: true }); }
  return { q: cut(d.statement, 200), a: cut(d.sideA, 60), b: cut(d.sideB, 60), na: d.countA, nb: d.countB, top: top.filter(x => x.text) };
}
export const stormsOf = (tags: { key: string; viewers?: number | null }[]) => tags.filter(t => cut(t.key, 50).length > 1).slice(0, 7).map(t => ({ name: '#' + cut(t.key, 50).replace(/^#/, ''), n: typeof t.viewers === 'number' ? t.viewers : null }));
export type Beat = { w: string; k: 'big' | 'line' | 'dawn' | 'night' | 'pop' };
/** The day as short cards. Only what is known: a part that did not answer, or is zero, gets no card; nothing known = no film. */
export function beatsOf(f: { day: string; unread: number; due: number; overdue: number; tags: string[] }, w: { today: string; unread: string; due: string; overdue: string; near: string; bye: string }): Beat[] | null {
  const mid: Beat[] = [], say = (s: string, n: number) => { if (n > 0) { mid.push({ w: s.replace('{n}', String(n)), k: 'line' }); mid.push({ w: String(n), k: 'pop' }); } };
  say(w.unread, f.unread); say(w.due, f.due); say(w.overdue, f.overdue);
  if (f.tags.length) { mid.push({ w: w.near, k: 'line' }); f.tags.slice(0, 5).forEach(t => mid.push({ w: '#' + cut(t, 40).replace(/^#/, ''), k: 'big' })); }
  return mid.length ? [{ w: w.today, k: 'dawn' }, { w: f.day, k: 'line' }, ...mid, { w: w.bye, k: 'night' }] : null;
}
