// The call list's filters and pages (GET /calls).
export const CALL_KINDS = ['all', 'missed', 'in', 'out'] as const;
export type CallKind = typeof CALL_KINDS[number];
export const CALLS_PAGE = 50;
/** The first page of everything is the address older servers know. */
export const callsPath = (kind: CallKind, last?: string) => `/calls?limit=${CALLS_PAGE}${kind === 'all' ? '' : `&kind=${kind}`}${last ? `&before=${encodeURIComponent(last)}` : ''}`;

type Call = { direction?: string; status?: string; answeredAt?: number | null; endedAt?: number | null };
/** What a row of the call list says about a call, in people's words: "Outgoing · 3 min", "Outgoing · No answer", "Incoming · Missed", "Incoming · Declined".
 *  It used to show the server's word ("Outgoing · rejected", "Outgoing · missed"). `t` is the app's $t, so the words can be translated. */
export function callWords(c: Call, t: (key: string, words: string) => string): string {
  const out = c.direction === 'out', K = 'app.chat.callList.', ms = c.answeredAt && c.endedAt ? c.endedAt - c.answeredAt : 0; const min = Math.floor(ms / 60_000);
  const long = ms <= 0 ? '' : ms < 60_000 ? t(K + 'sec', '{n} sec').replace('{n}', String(Math.max(1, Math.round(ms / 1000)))) : min < 60 ? t(K + 'min', '{n} min').replace('{n}', String(min))
    : t(K + 'hour', '{h} h {n} min').replace('{h}', String(Math.floor(min / 60))).replace('{n}', String(min % 60));
  const how = long || (c.status === 'missed' ? (out ? t(K + 'no_answer', 'No answer') : t(K + 'missed', 'Missed')) : c.status === 'rejected' ? t(K + 'declined', 'Declined') : c.status === 'ringing' ? t(K + 'ringing', 'Ringing') : c.status === 'answered' ? t(K + 'now', 'On the call now') : '');
  return [out ? t(K + 'out', 'Outgoing') : t(K + 'in', 'Incoming'), how].filter(Boolean).join(' · ');
}

type Row = Call & { id: string; startedAt: number };
/** Group calls between the ordinary ones, newest first (groupCallLog, OFF). While older pages are still to come, a group call older than the last row shown waits. */
export function withGroups<R extends Row>(rows: readonly R[], groups: readonly R[], kind: CallKind, end: boolean): R[] {
  const from = end || !rows.length ? 0 : rows[rows.length - 1].startedAt;
  const mine = groups.filter(g => g.startedAt >= from && (kind === 'all' || (kind === 'missed' ? g.status === 'missed' && g.direction !== 'out' : g.direction === kind)));
  return mine.length ? [...rows, ...mine].sort((a, b) => b.startedAt - a.startedAt) : [...rows];
}
