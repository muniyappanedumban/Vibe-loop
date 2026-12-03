// My notes & plans (ONE LIST 1721, features.myPlans, OFF): what the person types, checked before it is sent. Pure (test/plans.test.ts).
const two = (n: number) => String(n).padStart(2, '0');
export const dateText = (d: Date) => `${two(d.getDate())}/${two(d.getMonth() + 1)}/${d.getFullYear()}`;
export const timeText = (d: Date) => `${two(d.getHours())}:${two(d.getMinutes())}`;
/** "10/12/2026" and "18:30" in the phone's own time → ms; null when there is no such day or time. */
export function whenOf(date: string, time: string): number | null {
  const d = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(date.trim()), t = /^(\d{1,2})[:.](\d{2})$/.exec(time.trim()); if (!d || !t) return null;
  const [day, month, year, h, m] = [d[1], d[2], d[3], t[1], t[2]].map(Number); if (h > 23 || m > 59) return null;
  const at = new Date(year, month - 1, day, h, m); return at.getFullYear() === year && at.getMonth() === month - 1 && at.getDate() === day ? at.getTime() : null;
}
export const tagsOf = (s: string): string[] => [...new Set(s.split(/[\s,#]+/).map(x => x.trim().toLowerCase().slice(0, 30)).filter(Boolean))].slice(0, 20);
/** Shared by someone else: can be read here, only its owner can change or remove it. */
export const isMine = (x: { owner?: string }, me: string | null | undefined) => !x.owner || x.owner === me;
/** Coming plans first, the nearest on top; then past ones, the latest on top. A yearly one (a birthday) never counts as past. */
export function inOrder<E extends { at: number; yearly?: boolean }>(all: E[], now: number): E[] {
  const next = (e: E) => { if (!e.yearly || e.at >= now) return e.at; const d = new Date(e.at); d.setFullYear(new Date(now).getFullYear()); if (d.getTime() < now - 86_400_000) d.setFullYear(d.getFullYear() + 1); return d.getTime(); };
  const day = now - 86_400_000; return [...all].sort((a, b) => { const x = next(a), y = next(b), px = x < day, py = y < day; return px !== py ? (px ? 1 : -1) : px ? y - x : x - y; });
}
/** A reminder notification says which thing it is about; that decides the list it opens. */
export const tabOf = (p: any): 'notes' | 'plans' | 'tasks' | null => p?.taskId ? 'tasks' : p?.eventId ? 'plans' : p?.noteId ? 'notes' : null;
/** "Save to my notes" (audit E/030). Notes are kept on the server, so never what is end-to-end encrypted or meant to disappear, and nothing from a locked or hidden chat. */
export const canNote = (m: { kind: string; text?: string; enc?: unknown; plain?: string; deleted?: boolean; expiresAt?: number | null; pending?: boolean }, c: { id: string; locked?: boolean; fadeSec?: number | null; e2ee?: boolean; privacy?: { inForce?: boolean } | null }, v: { on: boolean; ready: boolean; ids: readonly string[] }) =>
  m.kind === 'text' && !!m.text?.trim() && !m.enc && m.plain === undefined && !m.deleted && !m.pending && !m.expiresAt && !c.locked && !c.fadeSec && !c.e2ee && !c.privacy?.inForce && (!v.on || (v.ready && !v.ids.includes(c.id)));
/** The next plans that can be sent into a chat. A yearly one has its own turn each year, so it isn't a date to share. */
export const coming = <E extends { at: number; yearly?: boolean }>(all: E[], now: number, max = 5): E[] => all.filter(e => !e.yearly && e.at > now).sort((a, b) => a.at - b.at).slice(0, max);
/** Friends to pick from: those picked are always shown, the others by what was typed. */
export const findPeople = <F extends { id: string; name: string; handle: string }>(all: F[], q: string, picked: string[]): F[] => { const x = q.trim().toLowerCase().replace(/^@/, ''); return all.filter(f => picked.includes(f.id) || !x || f.name.toLowerCase().includes(x) || f.handle.toLowerCase().includes(x)); };
export type ExportNote = { title?: string | null; body?: string | null; url?: string | null; tags?: string[]; private?: boolean };
/** My notes as one text to keep. */
export const notesText = (all: ExportNote[], withPrivate: boolean): string => (Array.isArray(all) ? all : []).filter(n => withPrivate || !n.private).map(n => [n.title, n.url, n.body, n.tags?.length ? n.tags.map(x => `#${x}`).join(' ') : ''].filter(Boolean).join('\n')).filter(Boolean).join('\n\n----\n\n');
