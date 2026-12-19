// R123 Trust & Seals staff screens (vibeloop8 server, §12 of R123_DESIGN). Pure; test/trustDesk.test.ts.
export type Doc = { id: string; kind: string; last4: string | null; status: string; reason: string | null; files: number | unknown[]; userId: string; seen: number; alsoOn?: number; sameFile?: number; at: number };
export type Check = { id: string; kind: string; slab?: string | null; scope: string; docs: string[]; status: string; reason: string | null; userId: string; seen: number; at: number; first?: 'you' | 'other' };
export const REASON_MIN = 10, REASON_MAX = 300;
export const KEEP = { docFileKeepDays: [1, 90], consentKeepDays: [365, 2555] } as const;   // the server's ranges (vibeloop5 condition)

/** Why a file view can't be sent yet, or null. The reason is written to the audit log; it never goes in the URL. */
export const viewProblem = (reason: string) => { const r = reason.trim(); return r.length < REASON_MIN ? `Say why (at least ${REASON_MIN} characters)` : r.length > REASON_MAX ? `Up to ${REASON_MAX} characters` : null; };

/** A decision body; every decision carries the version read (seen) so an edit made meanwhile gets 409. Refusals need a reason. */
export function docDecision(d: Doc, action: 'accept' | 'refuse' | 'reupload', reason: string, opts: { unmaskedAadhaar?: boolean; due?: number } = {}): { body?: object; problem?: string } {
  const r = reason.trim();
  if (opts.unmaskedAadhaar) {
    if (d.kind !== 'aadhaar') return { problem: 'Only for Aadhaar pictures' };
    return { body: { action: 'refuse', code: 'unmasked_aadhaar', reason: '', seen: d.seen } };   // the server writes the fixed reason and deletes the file now
  }
  if (action !== 'accept' && !r) return { problem: 'Tell the person why' };
  if (r.length > REASON_MAX) return { problem: `Up to ${REASON_MAX} characters` };
  return { body: { action, reason: r, seen: d.seen, ...(action === 'reupload' && opts.due ? { due: opts.due } : {}) } };
}

export function checkDecision(k: Check, action: 'approve' | 'refuse' | 'unable', reason: string): { body?: object; problem?: string } {
  const r = reason.trim();
  if (action !== 'approve' && !r) return { problem: 'Tell the person why' };
  if (r.length > REASON_MAX) return { problem: `Up to ${REASON_MAX} characters` };
  return { body: { action, reason: r, seen: k.seen } };
}

/** Retention numbers outside the server's ranges are flagged before saving; a valid change still waits for a second person (202). */
export function keepProblem(k: keyof typeof KEEP, v: number): string | null {
  const [lo, hi] = KEEP[k]; return Number.isInteger(v) && v >= lo && v <= hi ? null : `${lo}–${hi} days`;
}
