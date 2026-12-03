// Lead form inbox: what the server's statuses and counts mean in words (GET /lead-forms/{id}/funnel, POST .../responses/{rid}/dispute).
export type Funnel = { views: number; responses: number; duplicates: number; remaining: number | null; byPlacement: { id: string; kind: string; views: number; responses: number; duplicates: number }[] };
const PLACE: Record<string, string> = { web: 'Web link', qr: 'QR code', post: 'Post', company: 'Company page', group: 'Hush group', chat: 'Hush chat' };
export const placeName = (kind: string) => PLACE[kind] ?? kind.replace(/_/g, ' ');
export function funnelText(f: Funnel): string {
  const n = (x: number, one: string, many: string) => `${x.toLocaleString('en-IN')} ${x === 1 ? one : many}`;
  return [n(f.views, 'view', 'views'), n(f.responses, 'answer', 'answers'), ...(f.duplicates ? [`${n(f.duplicates, 'repeat answer', 'repeat answers')} not counted`] : []),
    ...(f.remaining === null ? [] : [f.remaining ? `${f.remaining.toLocaleString('en-IN')} left until your limit` : 'your limit is reached'])].join(' · ');
}
/** The places worth comparing: only with two or more, best first. */
export const places = (f: Funnel) => f.byPlacement.length > 1 ? [...f.byPlacement].sort((a, b) => b.responses - a.responses || b.views - a.views) : [];

export const STEPS: [string, string][] = [['new', 'New'], ['contacted', 'Contacted'], ['qualified', 'Qualified'], ['converted', 'Converted'], ['invalid', 'Not valid']];
/** A disputed answer is with our team: the owner can't move it on, or the check would be lost. */
export const beingChecked = (status: string) => status === 'disputed';
/** Our team can give money back only for an answer that was charged, and checks each one once. */
export const canReport = (r: { status: string; note?: string; billing?: { billed: boolean } }) => !!r.billing?.billed && !['disputed', 'invalid'].includes(r.status) && !/^\[staff /m.test(r.note ?? '');
export const reasonOk = (s: string) => s.trim().length >= 5 && s.trim().length <= 500;

/** Departments as the server keeps them: single spaces, 60 letters, no two the same, 50 at most. null: nothing to add. */
export function withDepartment(list: string[], name: string): string[] | null {
  const d = name.trim().replace(/\s+/g, ' ').slice(0, 60);
  return d && list.length < 50 && !list.some(x => x.toLowerCase() === d.toLowerCase()) ? [...list, d] : null;
}

/** A response's note holds the owner's words and the lines of a check ("[dispute] …", "[staff valid] …"). Only the first part is edited; the rest stays as it is. */
export function noteParts(note = ''): { mine: string; log: string } {
  const i = note.search(/^\[(dispute|staff (valid|invalid))\] /m);
  return i < 0 ? { mine: note, log: '' } : { mine: note.slice(0, i).trim(), log: note.slice(i) };
}
export const joinNote = (mine: string, log: string) => [mine.trim(), log].filter(Boolean).join('\n');
