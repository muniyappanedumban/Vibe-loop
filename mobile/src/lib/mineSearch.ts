// "Yours" in Search (audit E/085, features.mineSearch, OFF): finds the person's own notes, plans, tasks and saved Drops, on the phone. Pure (test/mineSearch.test.ts).
export type Mine = { id: string; kind: 'note' | 'event' | 'task' | 'saved'; title: string; text: string; at?: number | null };
const s = (v: unknown) => (typeof v === 'string' ? v.trim() : '');
/** Private notes are left out: a search is often done with someone looking on. */
export const ofNotes = (items: any[]): Mine[] => items.filter(n => n && !n.private).map(n => ({ id: n.id, kind: 'note', title: s(n.title) || s(n.body).slice(0, 60) || s(n.url), text: [s(n.body), s(n.url), ...(n.tags ?? []).map((t: string) => `#${t}`)].filter(Boolean).join('\n'), at: null }));
export const ofEvents = (items: any[]): Mine[] => items.filter(Boolean).map(e => ({ id: e.id, kind: 'event', title: s(e.title), text: s(e.location), at: e.at ?? null }));
export const ofTasks = (items: any[]): Mine[] => items.filter(Boolean).map(t => ({ id: t.id, kind: 'task', title: s(t.title), text: [s(t.note), ...(t.checklist ?? []).map((c: any) => s(c?.text))].filter(Boolean).join('\n'), at: t.due ?? null }));
export const ofSaved = (posts: any[]): Mine[] => posts.map(p => ({ id: p.id, kind: 'saved', title: s(p.text).slice(0, 80) || 'Drop', text: s(p.text), at: null }));

/** Every word has to be there, in any order. Matches in the title come first; the order is kept otherwise. */
export function findMine(all: Mine[], q: string, most = 20): Mine[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean); if (!words.length) return [];
  const has = (t: string) => words.every(w => t.toLowerCase().includes(w));
  const hit = all.filter(m => has(`${m.title}\n${m.text}`)); return [...hit.filter(m => has(m.title)), ...hit.filter(m => !has(m.title))].slice(0, most);
}
