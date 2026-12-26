// What the live photos with real data are told (components/engines/LiveReal.tsx). Pure (test/liveEngines.test.ts).
export type Photo = { url: string; at: number };
/** Seven days, oldest first, each as a share of the loudest one; null when nothing was counted or the server sent something else. */
export function weekOf(week: { d: number; n: number }[] | undefined, names: string[]): { day: string; part: number }[] | null {
  if (!Array.isArray(week) || week.length !== 7) return null; const top = Math.max(...week.map(x => x.n)); if (!(top > 0)) return null; return week.map(x => ({ day: names[x.d] ?? '', part: Math.max(0, x.n) / top }));
}
/** The month of each photo in India's time, in the words of the person's language. */
export const monthsOf = (at: number[], lang?: string | null): string[] => at.map(t => { const o = { month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' } as const; try { return new Date(t).toLocaleDateString(`${lang || 'en'}-IN`, o); } catch { return new Date(t).toLocaleDateString('en-IN', o); } });
/** The photos among what a chat shared: no videos, nothing meant to be seen once. */
export const photosOf = (items: any[]): Photo[] => items.filter(x => x?.kind !== 'snap' && x?.attachment?.url && x.attachment.kind !== 'video' && !String(x.attachment.mime ?? '').startsWith('video/')).map(x => ({ url: x.attachment.url, at: x.at }));
