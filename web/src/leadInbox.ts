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

export const STEPS: [string, string][] = [['new', 'New'], ['assigned', 'Assigned'], ['contacted', 'Contacted'], ['interested', 'Interested'], ['qualified', 'Qualified'],
  ['converted', 'Converted'], ['no_interest', 'Not interested'], ['invalid', 'Not valid'], ['closed', 'Closed']];   // R169 §2: the owner's 9 lead statuses
/** A disputed answer is with our team: the owner can't move it on, or the check would be lost. */
export const beingChecked = (status: string) => status === 'disputed';
/** Our team can give money back only for an answer that was charged, and checks each one once. */
export const canReport = (r: { status: string; note?: string; billing?: { billed: boolean } }) => !!r.billing?.billed && r.status !== 'disputed' && !/^\[staff /m.test(r.note ?? '');
/** What to ask before an answer is deleted. A charge can only be given back while the answer is there. */
export const deleteAsk = (r: { status: string; billing?: { billed: boolean } }) => 'Delete this answer? It can’t be brought back.'
  + (r.billing?.billed ? ` You paid for it, and ${r.status === 'disputed' ? 'our team is still checking it: after deleting it' : 'after deleting it'} the charge can’t be returned.` : '');
export const reasonOk = (s: string) => s.trim().length >= 5 && s.trim().length <= 500;

/** Departments as the server keeps them: single spaces, 60 letters, no two the same, 50 at most. null: nothing to add. */
export function withDepartment(list: string[], name: string): string[] | null {
  const d = name.trim().replace(/\s+/g, ' ').slice(0, 60);
  return d && list.length < 50 && !list.some(x => x.toLowerCase() === d.toLowerCase()) ? [...list, d] : null;
}

/** A response's note holds the owner's words and the lines of a check ("[dispute] …", "[staff valid] …"). The owner edits only the first part; the server keeps the rest. */
export function ownNote(note = ''): string {
  const i = note.search(/^\[(dispute|staff (valid|invalid))\] /m);
  return (i < 0 ? note : note.slice(0, i)).trim();
}
