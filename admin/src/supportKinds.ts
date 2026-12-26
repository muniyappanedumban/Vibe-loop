/** Times per kind of ticket (support_kinds.py). Typed in hours, kept in minutes; the server checks the same limits. No screen code. */
export type KindRow = { id: string; name: string; reply: number | null; solve: number | null; clock: 'hours' | 'always'; priority: 'normal' | 'high' | null; who: string | null; higher: string | null };
export const toMin = (hours: string): number | null => { const n = Number(hours); return hours.trim() === '' || !Number.isFinite(n) ? null : Math.round(n * 60); };
export const plainMin = (m: number): string => (m < 60 ? `${m} minutes` : `${Math.round((m / 60) * 100) / 100} hours`);
export function timesProblem(rows: KindRow[]): string | null {
  for (const r of rows) {
    if (r.reply != null && (r.reply < 15 || r.reply > 1440)) return `${r.name}: the reply time must be 15 minutes to 24 hours.`;
    if (r.solve != null && (r.solve < 15 || r.solve > 10_080)) return `${r.name}: the time to solve must be 15 minutes to 7 days.`;
    if (r.reply != null && r.solve != null && r.solve < r.reply) return `${r.name}: the time to solve can't be shorter than the time to reply.`;
  }
  return null;
}
