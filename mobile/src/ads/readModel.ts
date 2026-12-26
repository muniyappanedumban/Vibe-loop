// Ads Manager app (R176), the read screens: pure helpers, no network, no React.
import { num, date } from '../lib/locale';

/** A count, or a dash when the server holds it back (null: too few people to show). */
export const countOrDash = (n: number | null | undefined) => (n == null ? '—' : num(n, 3));

/** Clicks per hundred impressions, one decimal; a dash when either number is held back or there were no impressions. */
export function ctrText(impressions: number | null | undefined, clicks: number | null | undefined): string {
  if (impressions == null || clicks == null || impressions <= 0) return '—';
  return `${(Math.round((clicks / impressions) * 1000) / 10).toFixed(1)}%`;
}

/** Totals of a report's days (a campaign's own impressions, clicks and spend, summed by the day rows the server sent). */
export function dayTotals(days: { impressions: number; clicks: number; spend: number }[]) {
  return days.reduce((t, d) => ({ impressions: t.impressions + (d.impressions || 0), clicks: t.clicks + (d.clicks || 0), spend: t.spend + (d.spend || 0) }),
    { impressions: 0, clicks: 0, spend: 0 });
}

/** A lead in one line: the person's own answers, in the order the form gave them, at most three, never more than 80 letters. */
export function leadLine(fields: Record<string, string> | null | undefined): string {
  const parts = Object.entries(fields ?? {}).filter(([, v]) => typeof v === 'string' && v.trim()).slice(0, 3).map(([k, v]) => `${k}: ${v.trim()}`);
  const s = parts.join(' · '); return s.length > 80 ? s.slice(0, 79) + '…' : s;
}

/** An invoice line's GST rate, from basis points (1800 → "18%"). */
export const rateText = (bps: number | null | undefined) => (bps == null ? '' : `${Math.round(bps) / 100}%`);

/** Which tax an invoice shows: inside one state CGST + SGST, between states IGST (the server has split it already). */
export function taxRows(inv: { cgst: number; sgst: number; igst: number }): { label: string; amount: number }[] {
  return inv.igst ? [{ label: 'IGST', amount: inv.igst }] : [{ label: 'CGST', amount: inv.cgst }, { label: 'SGST', amount: inv.sgst }];
}

/** A day of the India calendar as the website shows it, e.g. "7 Dec 2026". */
export const dayText = (ms: number) => date(new Date(ms), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

/** A Learn article as plain paragraphs, never HTML (the website's learnModel.paragraphs): blank lines split paragraphs; a block whose
 *  lines all start with "- " is a list. */
export type Para = { kind: 'p' | 'li'; text: string };
export function paragraphs(body: string | null | undefined): Para[] {
  return (body ?? '').replace(/\r/g, '').split(/\n{2,}/).flatMap((block): Para[] => {
    const lines = block.split('\n').map(l => l.trim()).filter(Boolean);
    if (lines.length && lines.every(l => /^[-•*] /.test(l))) return lines.map(l => ({ kind: 'li' as const, text: l.replace(/^[-•*] /, '') }));
    return lines.length ? [{ kind: 'p' as const, text: lines.join(' ') }] : [];
  });
}
