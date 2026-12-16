// A story ad with several pages (features.adStoryPages, OFF): 2 to 5 full-screen photos or videos, one after the other, always labelled.
type Media = { url?: string; kind?: string; durationSec?: number | null; headline?: string | null };
export type AdPage = { url: string; video: boolean; title: string; ms: number };
/** The pages, or null when the switch is off or there is only one: the ad then looks as it always did. */
export function adPages(ad: { creative?: { format?: string; media?: Media[] | null } | null } | null, on: boolean): AdPage[] | null {
  if (!on || ad?.creative?.format !== 'blink') return null;
  const out = (ad.creative.media ?? []).filter(m => m.url && (m.kind === 'image' || m.kind === 'video')).slice(0, 5)
    .map(m => ({ url: m.url!, video: m.kind === 'video', title: (m.headline ?? '').trim(), ms: m.kind === 'video' ? (Math.min(m.durationSec || 15, 15) + 4) * 1000 : 5000 }));   // a video: its length and time to load
  return out.length > 1 ? out : null;
}
/** Where a tap goes: the left third goes back, the rest goes on. null: past the last page. */
export const pageAfter = (i: number, n: number, back: boolean): number | null => back ? Math.max(0, i - 1) : i + 1 < n ? i + 1 : null;
