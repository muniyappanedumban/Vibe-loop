// Creator hub cards (features.creatorHubCards, OFF): this week's planned posts, posts that didn't go out, brand work due soon, money waiting vs paid.
// Pure: the screen fetches (GET /posts/scheduled, /me/applications, /me/earnings and the phone's outbox) and these helpers only sort and count.
import { istDay } from './dropCalendar';

const DAY = 86_400_000;
export type Planned = { id: string; text?: string | null; publishAt?: number | null };
export type Work = { id: string; status: string; brief: { title: string; deadline: number } | null };
export type Sent = { id: string; kind: string; status: string; account: string; label: string; error?: string };

/** The next seven India days from today, each with how many planned posts go out that day. */
export function weekStrip(now: number, items: Planned[]): { key: string; day: number; count: number; today: boolean }[] {
  const counts = new Map<string, number>();
  for (const p of items) if (p.publishAt && Number.isFinite(p.publishAt)) { const k = istDay(p.publishAt); counts.set(k, (counts.get(k) ?? 0) + 1); }
  return Array.from({ length: 7 }, (_, i) => { const k = istDay(now + i * DAY); return { key: k, day: Number(k.slice(8, 10)), count: counts.get(k) ?? 0, today: i === 0 }; });
}

/** Planned posts going out within the next seven days (from the start of today, India time), soonest first. */
export function plannedThisWeek(now: number, items: Planned[]): Planned[] {
  const keys = new Set(weekStrip(now, []).map(d => d.key));
  return items.filter(p => p.publishAt && keys.has(istDay(p.publishAt))).sort((a, b) => (a.publishAt ?? 0) - (b.publishAt ?? 0));
}

/** Brand work that still needs the creator (accepted, or a change was asked) whose last day is within `days` or has passed. Soonest first. */
export function workDue(now: number, work: Work[], days = 7): (Work & { late: boolean })[] {
  return work.filter(w => (w.status === 'accepted' || w.status === 'fix') && w.brief && w.brief.deadline <= now + days * DAY)
    .map(w => ({ ...w, late: w.brief!.deadline < now })).sort((a, b) => a.brief!.deadline - b.brief!.deadline);
}

/** Posts of this account that the phone tried to send and couldn't. */
export const failedPosts = (items: Sent[], account: string | null | undefined): Sent[] => items.filter(i => i.kind === 'post' && i.status === 'failed' && i.account === (account ?? 'none'));

/** Money from GET /me/earnings (paise): what is still waiting (pending and held) and what was paid out. Null when the answer has no numbers. */
export function moneySplit(b: { pending?: unknown; held?: unknown; paid?: unknown } | null | undefined): { waiting: number; held: number; paid: number } | null {
  const n = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : null);
  const p = n(b?.pending), h = n(b?.held), d = n(b?.paid);
  return p === null || d === null ? null : { waiting: p, held: h ?? 0, paid: d };
}
