// The call list's filters and pages (GET /calls).
export const CALL_KINDS = ['all', 'missed', 'in', 'out'] as const;
export type CallKind = typeof CALL_KINDS[number];
export const CALLS_PAGE = 50;
/** The first page of everything is the address older servers know. */
export const callsPath = (kind: CallKind, last?: string) => `/calls?limit=${CALLS_PAGE}${kind === 'all' ? '' : `&kind=${kind}`}${last ? `&before=${encodeURIComponent(last)}` : ''}`;
