/** The RAJI task list and "when this happens" (server raji_tasks.py). Pure, tested. */
export type Pri = 'low' | 'normal' | 'high';
export type Task = { id: string; trigger: string; dueAt: number; action: string; payload?: { text?: string }; status: string; result?: string | null; error?: string | null; priority?: Pri; deadline?: number | null; until?: number | null; plannedAt?: number };
export const isOpen = (t: { status: string }) => ['waiting', 'paused', 'held'].includes(t.status);
export const late = (t: Task, now: number) => isOpen(t) && !!t.deadline && t.deadline < now;
const rank: Record<Pri, number> = { high: 0, normal: 1, low: 2 };
/** Open ones first: late, then by priority, then the next time. Finished ones after, newest first. */
export const sorted = (all: Task[], now: number): Task[] => [...all].sort((a, b) => {
  const oa = isOpen(a), ob = isOpen(b); if (oa !== ob) return oa ? -1 : 1; if (!oa) return b.dueAt - a.dueAt;
  const l = Number(late(b, now)) - Number(late(a, now)); return l || rank[a.priority ?? 'normal'] - rank[b.priority ?? 'normal'] || a.dueAt - b.dueAt;
});
export const isTime = (s: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(s.trim());
export type What = 'stock' | 'likes' | 'comments' | 'followers';
export type Watch = { id: string; what: What; target?: string | null; name: string; n: number; text: string; until: number; days: number; on: boolean; now: number | null; state: 'watching' | 'reached' | 'held' | 'ended' | 'gone' };
export const needs = (w: What): 'products' | 'posts' | null => w === 'stock' ? 'products' : w === 'followers' ? null : 'posts';
export const ready = (what: What, target: string | null, n: string) => Number.isInteger(Number(n)) && Number(n) >= 1 && (needs(what) === null || !!target);
