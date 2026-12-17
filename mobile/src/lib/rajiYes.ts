/** One clear yes (server raji_yes.py): what a request says about its cost and its end time, and what to send with the yes. Pure, tested. */
export type Ask = { id: string; kind: string; title?: string; canEdit?: boolean; draft: string; where?: string; costPaise?: number; endsAt?: number; status: string; fp?: string };
export type Receipt = { id: string; title: string; words: string; where: string; costPaise: number; status: 'done' | 'failed' | 'ended' | 'unsure'; result: string; at: number };
export const cost = (paise?: number) => (paise ?? 0) > 0 ? `₹${((paise ?? 0) / 100).toLocaleString('en-IN')}` : '₹0';
/** Whole hours left, or minutes in the last hour; 0 once it has ended. */
export const left = (endsAt: number | undefined, now: number): { n: number; unit: 'h' | 'min' } | null => {
  if (!endsAt) return null; const ms = Math.max(0, endsAt - now);
  return ms >= 3_600_000 ? { n: Math.floor(ms / 3_600_000), unit: 'h' } : { n: Math.ceil(ms / 60_000), unit: 'min' };
};
/** The mark of what the person saw goes with the yes; without one (the part is off) nothing extra is sent. */
export const yesBody = (it: { fp?: string }) => (it.fp ? { fp: it.fp } : undefined);
