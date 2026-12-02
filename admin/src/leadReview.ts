// R114 lead-form review (vibeloop8 server fcd4ee6ab): what a reviewer sees and may send. Pure; test/leadReview.test.ts.
export type HeldForm = { id: string; name: string; purpose?: string; seen: number; at: number; fields?: unknown[]; consent?: unknown; thankYou?: unknown;
  questions?: { label?: string; type?: string; options?: string[]; required?: boolean }[]; owner: { id: string; handle: string | null } };
export const REASON_MAX = 300;

/** null when the decision may be sent, else why not (the server says the same: a refusal needs a reason). */
export function decisionProblem(action: 'approve' | 'refuse', reason: string): string | null {
  const r = reason.trim();
  if (r.length > REASON_MAX) return `Up to ${REASON_MAX} characters`;
  if (action === 'refuse' && !r) return 'Tell the owner why';
  return null;
}

/** The body sent: always the version the reviewer read, so an edit made meanwhile is refused (409) instead of approved unseen. */
export const decisionBody = (f: HeldForm, action: 'approve' | 'refuse', reason: string) => ({ action, reason: action === 'refuse' ? reason.trim() : '', seen: f.seen });

/** Every question as plain text, so nothing in a form is hidden from the reviewer. */
export const questionLines = (f: HeldForm) => (f.questions ?? []).map(q =>
  `${q.label ?? '(no label)'}${q.required ? ' *' : ''} · ${q.type ?? 'text'}${q.options?.length ? ` (${q.options.join(' / ')})` : ''}`);

export const isStale = (status: number) => status === 409;
