// R190 (vibeloop2 design check): the server's bare framework words never reach a person. Anything else passes through.
const RAW: Record<string, string> = {
  'not found': "This isn't available right now.",
  'method not allowed': "This can't be done here right now.",
  'not enabled': "This isn't switched on right now.",
  'not available': "This isn't available right now.",
  'internal server error': 'Something went wrong on our side. Try again in a moment.',
};
export const plainError = (msg: string): string => RAW[msg.trim().toLowerCase()] ?? msg;

/** A box the server could not take: its answer is a list of fields in the words of the framework. The person read "Request failed (422)" (form test, 26 Dec). */
const field = (loc: unknown): string => { const l = (Array.isArray(loc) ? loc : []).filter(x => typeof x === 'string' && !['body', 'query', 'path'].includes(x)); return String(l[l.length - 1] ?? '').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ').toLowerCase(); };
const many = (n: unknown, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;
function oneBox(x: any): string {
  const f = field(x?.loc), type = String(x?.type ?? ''), c = x?.ctx ?? {}, it = f ? `"${f}"` : 'one of the boxes';
  if (type === 'value_error' || type === 'assertion_error') { const m = String(x?.msg ?? '').replace(/^(Value|Assertion) error, ?/, '').trim(); if (m) return m[0].toUpperCase() + m.slice(1); }
  if (type === 'missing' || (type === 'string_too_short' && c.min_length === 1)) return `Please fill in ${it}.`;
  if (type === 'string_too_short') return `Please write at least ${many(c.min_length, 'letter')} in ${it}.`;
  if (type === 'string_too_long') return `Please write at most ${many(c.max_length, 'letter')} in ${it}.`;
  if (type === 'too_short') return `Please choose at least ${many(c.min_length, 'thing')} for ${it}.`;
  if (type === 'too_long') return `Please choose at most ${many(c.max_length, 'thing')} for ${it}.`;
  if (type === 'greater_than_equal') return `The number in ${it} must be ${c.ge} or more.`;
  if (type === 'greater_than') return `The number in ${it} must be more than ${c.gt}.`;
  if (type === 'less_than_equal') return `The number in ${it} must be ${c.le} or less.`;
  if (type === 'less_than') return `The number in ${it} must be less than ${c.lt}.`;
  if (/^(int|float|decimal)_/.test(type)) return `Please write a number in ${it}.`;
  if (/^(date|time)/.test(type)) return `Please check the date or time in ${it}.`;
  return `Please check ${it}.`;
}
/** The words for any refusal of the server: its own sentence, the first two boxes to put right, or a plain sentence when it said nothing. */
/** A server fault carries the request's number (x-request-id): the same number is in the staff fault list, so support finds it at once (27 Dec). */
export const withRef = (status: number, msg: string, rid?: string | null) => (status >= 500 && rid && /^[\w-]{6,64}$/.test(rid) && !msg.includes(rid) ? `${msg} Reference ${rid.slice(0, 16)}.` : msg);
export function refusal(status: number, detail: unknown): string {
  if (typeof detail === 'string' && detail.trim()) return plainError(detail);
  if (Array.isArray(detail) && detail.length) return [...new Set(detail.map(oneBox))].slice(0, 2).map(s => /[.!?]$/.test(s) ? s : s + '.').join(' ');
  if (typeof (detail as any)?.message === 'string') return (detail as any).message;
  return status >= 500 ? RAW['internal server error'] : status === 404 ? RAW['not found'] : status === 413 ? 'This file is too large.' : status === 429 ? 'Too many tries. Wait a moment and try again.' : 'That did not work. Check what you entered and try again.';
}
