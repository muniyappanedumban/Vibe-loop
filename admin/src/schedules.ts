// Scheduled switches (FeatureSchedules page): pure helpers, mirroring the server's checks in feature_schedule.put_items (test/schedules.test.ts).
export type Sched = { key: string; feature: string; on: boolean; startAt: number; endAt?: number | null; zones?: string[]; note?: string };
const IST = 330 * 60_000;
export const msToIst = (ms?: number | null) => (ms ? new Date(ms + IST).toISOString().slice(0, 16) : '');
export const istToMs = (v: string): number | null => (v ? Date.parse(v + ':00Z') - IST : null);

/** What the server would refuse, said before saving; null when fine. */
export function scheduleProblem(rows: Sched[], zones?: string[]): string | null {
  if (rows.length > 100) return 'Up to 100 schedules';
  const seen = new Set<string>();
  for (const r of rows) {
    if (!/^[a-z0-9_-]{2,30}$/.test(r.key) || seen.has(r.key)) return `Each schedule needs a unique name (a-z, 0-9, - _): "${r.key}"`;
    seen.add(r.key);
    if (!r.feature) return `${r.key}: pick a feature`;
    if (r.endAt != null && r.endAt <= r.startAt) return `${r.key}: "until" must be after "from"`;
    if ((r.note ?? '').length > 200) return `${r.key}: note up to 200 characters`;
    if (zones && (r.zones ?? []).some(z => !zones.includes(z))) return `${r.key}: a zone that doesn't exist (it would never match)`;
  }
  return null;
}

/** Planned maintenance (planned_work.py): what = "app", "area:<id>" or a feature. */
export type Planned = { key: string; what: string; title: string; body: string; startAt: number; endAt: number; zones: string[] };
/** What the server would refuse, said before saving; null when fine. Rows that ended are left alone. */
export function plannedProblem(rows: Planned[], now: number): string | null {
  for (const w of rows) {
    const n = w.title.trim() || 'New row'; if (w.endAt <= now && w.startAt < w.endAt && w.title) continue;
    if (w.title.trim().length < 3) return 'Write a title of 3 letters or more: people read it';
    if (!w.what) return `${n}: choose what is paused`;
    if (w.endAt <= w.startAt) return `${n}: the end must be after the start`;
    if (w.endAt <= now) return `${n}: the end has passed already`;
    if (w.endAt - w.startAt > 7 * 86_400_000) return `${n}: at most 7 days`;
  }
  return null;
}
export const plannedState = (w: Planned, now: number) => (w.endAt <= now ? 'Over' : w.startAt <= now ? 'Running now' : 'Planned');

/** "5, 10 ,20" → ["5","10","20"] (empty parts dropped). */
export const parseList = (v: string) => v.split(',').map(x => x.trim()).filter(Boolean);

/** A mood emoji is one emoji, ZWJ sequences included: at most 10 code points (server EMOJI_MAX; counted in code points, not UTF-16). */
export const emojiTooLong = (e: string) => [...(e ?? '')].length > 10;
