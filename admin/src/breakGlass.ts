// R138 B break-glass (emergency info): two people, a fixed reason list, a 15-minute read-only window, every view logged and the person told.
// Pure; test/breakGlass.test.ts. No police reason: legal requests go through the legal-order desk.
export const REASONS = ['risk_to_life', 'missing_person', 'child_safety', 'medical_emergency'] as const;
export type Reason = typeof REASONS[number];
export const REASON_TEXT: Record<Reason, string> = { risk_to_life: 'Risk to life', missing_person: 'Missing person', child_safety: 'Child safety', medical_emergency: 'Medical emergency' };
export type Req = { id: string; userShortId: string; reason: Reason; proofRef: string; note?: string; status: string; requestedAt: number; decidedAt?: number | null; approvedUntil?: number | null; mine?: boolean; canDecide?: boolean };
const SHORT_ID = /^(?=.*[A-HJKMNP-Z])(?=.*[2-9])[A-HJKMNP-Z2-9]{5}$/;   // R138 A: no 0 O 1 I L, at least one letter and one digit

/** Short IDs are typed with any case or spaces; the server takes them case- and space-insensitive. */
export const normId = (s: string) => s.replace(/\s+/g, '').toUpperCase();

export function requestProblem(b: { userShortId: string; reason: string; proofRef: string; note: string }): string | null {
  if (!SHORT_ID.test(normId(b.userShortId))) return 'A 5-character VibeLoop ID (letters and digits, no 0 O 1 I L)';
  if (!(REASONS as readonly string[]).includes(b.reason)) return 'Pick one of the reasons';
  if (b.proofRef.trim().length < 3) return 'Add the proof reference (ticket, call or case number)';
  if (b.note.trim().length > 300) return 'Note: up to 300 characters';
  return null;
}

/** The consent notice promises two senior staff: the one who asks is senior too (the server refuses anyone else). */
export const maySeeInfo = (role: string | undefined) => role === 'super_admin' || role === 'owner';

/** Who may do what with a request (the server checks the same; this only hides buttons). */
export const canApprove = (r: Req) => r.status === 'pending' && !r.mine && r.canDecide !== false;
/** "viewed": opened already; it may be read again until the 15 minutes end. */
export const canView = (r: Req, now: number) => (r.status === 'approved' || r.status === 'viewed') && !!r.mine && !!r.approvedUntil && now < r.approvedUntil;
export const minutesLeft = (r: Req, now: number) => (r.approvedUntil ? Math.max(0, Math.ceil((r.approvedUntil - now) / 60_000)) : 0);
